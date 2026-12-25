#ifndef __MACH_STOCK_SRAM_CONSOLE_H
#define __MACH_STOCK_SRAM_CONSOLE_H

#ifdef CONFIG_MTK_STOCK_SRAM_CONSOLE
void stock_sram_console_init(void);
void stock_sram_log(const char *text, unsigned int count);
#else
static inline void stock_sram_console_init(void) { }
static inline void stock_sram_log(const char *text, unsigned int count) { }
#endif

#endif
