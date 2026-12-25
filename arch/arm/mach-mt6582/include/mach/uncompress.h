#ifndef __MT_UNCOMPRESS_H
#define __MT_UNCOMPRESS_H

#include <asm/mach/arch.h>
#include <asm/mach/time.h>
#include <asm/mach/map.h>
#include <asm/mach-types.h>
#include <asm/page.h>
#include "mt_reg_base.h"

#define MT_UART_PHY_BASE IO_VIRT_TO_PHYS(UART1_BASE)

#define MT_UART_LSR *(volatile unsigned char *)(MT_UART_PHY_BASE+0x14)
#define MT_UART_THR *(volatile unsigned char *)(MT_UART_PHY_BASE+0x0)
#define MT_UART_LCR *(volatile unsigned char *)(MT_UART_PHY_BASE+0xc)
#define MT_UART_DLL *(volatile unsigned char *)(MT_UART_PHY_BASE+0x0)
#define MT_UART_DLH *(volatile unsigned char *)(MT_UART_PHY_BASE+0x4)
#define MT_UART_FCR *(volatile unsigned char *)(MT_UART_PHY_BASE+0x8)
#define MT_UART_MCR *(volatile unsigned char *)(MT_UART_PHY_BASE+0x10)
#define MT_UART_SPEED *(volatile unsigned char *)(MT_UART_PHY_BASE+0x24)


#ifdef CONFIG_MTK_STOCK_SRAM_CONSOLE
/* See stock_sram_console.c. The UART may be unclocked, and then never ready. */
#define STOCK_LOG(offset) (*(volatile unsigned int *)(0x0010DC00 + (offset)))
#define WDT_REG(offset) (*(volatile unsigned int *)(0x10007000 + (offset)))

static void arch_decomp_setup(void)
{
    unsigned int low, high;

    /* The bootloader leaves 10 seconds; take the longest the watchdog can do. */
    WDT_REG(0x04) = 0xFFE8;
    WDT_REG(0x08) = 0x1971;
    asm volatile("mrrc p15, 0, %0, %1, c14" : "=r" (low), "=r" (high));
    STOCK_LOG(0x20) = low;
    STOCK_LOG(0x04) = 0;
    STOCK_LOG(0x08) = 0;
    STOCK_LOG(0x14) = 0;
    STOCK_LOG(0x00) = 0x43474244;
}

static inline void putc(int c)
{
    unsigned int at = STOCK_LOG(0x04);

    if (at < 0x1B18) {
        *(volatile unsigned char *)(0x0010DC00 + 0xE4 + at) = c;
        STOCK_LOG(0x04) = at + 1;
        STOCK_LOG(0x08) = at + 1;
    }
}
#else
static void arch_decomp_setup(void)
{
    unsigned char tmp __attribute__((unused));

#if defined(CONFIG_MT_FPGA)
    MT_UART_LCR = 0x3;
    tmp = MT_UART_LCR;
    MT_UART_LCR = (tmp | 0x80);
    MT_UART_SPEED = 0x0;
    MT_UART_DLL = 0x0E;
    MT_UART_DLH = 0;
    MT_UART_LCR = tmp;
    MT_UART_FCR = 0x0047;
    MT_UART_MCR = (0x1 | 0x2);
#endif
}

/*
 * This does not append a newline
 */
static inline void putc(int c)
{
    while (!(MT_UART_LSR & 0x20));    
    MT_UART_THR = c;        
}
#endif

static inline void flush(void)
{
}

/*
 * nothing to do
 */
#define arch_decomp_wdog()

#endif

