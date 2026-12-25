/*
 * Mirror the kernel log into on-chip memory, in the layout that the stock
 * Android 4.2 kernel (3.4.5) of the iBall 7271-HD70 reads after a reboot and
 * shows as /proc/last_kmsg. Lets a failed start be read back without a UART.
 *
 * Fed straight from vprintk_emit(), so it works before any console exists.
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License version 2 as
 * published by the Free Software Foundation.
 */

#include <linux/init.h>
#include <linux/io.h>
#include <linux/kernel.h>
#include <linux/string.h>

#include <mach/mt_reg_base.h>
#include <mach/stock_sram_console.h>

#define LOG_BASE	((void __iomem *)(INTER_SRAM + 0xDC00))
#define LOG_SIG		0x43474244
#define LOG_START	0x04
#define LOG_USED	0x08
#define LOG_BINARY	0x14
#define LOG_UNPACK	0x20	/* set by uncompress.h */
#define LOG_DATA	0xE4
#define LOG_SIZE	0x1B18

static u32 log_start, log_used;
static bool log_ready;

static u32 clock_ms(void)
{
	u32 low, high;

	asm volatile("mrrc p15, 0, %0, %1, c14" : "=r" (low), "=r" (high));
	return low / 13000;
}

static void put(const char *text, unsigned int count)
{
	while (count--) {
		__raw_writeb(*text++, LOG_BASE + LOG_DATA + log_start);
		log_start = (log_start + 1) % LOG_SIZE;
		if (log_used < LOG_SIZE)
			log_used++;
	}
}

/* The caller holds logbuf_lock. */
void stock_sram_log(const char *text, unsigned int count)
{
	char stamp[12];

	if (!log_ready)
		return;
	put(stamp, scnprintf(stamp, sizeof(stamp), "%6u ", clock_ms()));
	put(text, count);
	put("\n", 1);
	__raw_writel(log_start, LOG_BASE + LOG_START);
	__raw_writel(log_used, LOG_BASE + LOG_USED);
	mb();
}

/* Called first thing in setup_arch(); head.S has mapped the memory by then. */
void __init stock_sram_console_init(void)
{
	u32 unpack = __raw_readl(LOG_BASE + LOG_UNPACK) / 13000;

	__raw_writel(0, LOG_BASE + LOG_START);
	__raw_writel(0, LOG_BASE + LOG_USED);
	__raw_writel(0, LOG_BASE + LOG_BINARY);
	__raw_writel(LOG_SIG, LOG_BASE);
	log_ready = true;
	printk(KERN_ALERT "stock sram log: unpacking took %u ms\n", clock_ms() - unpack);
}
