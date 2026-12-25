/*
 * KD070D23-40NA-A16 7" 1024x600 LVDS panel behind an MT8193 bridge.
 * Timings, bridge registers and power sequence match the stock firmware.
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License version 2 as
 * published by the Free Software Foundation.
 */

#include <linux/kernel.h>
#include <linux/string.h>
#include <linux/types.h>

#include <mach/mt_gpio.h>
#include <mach/mt_typedefs.h>
#include <mach/pmic_mt6323_sw.h>
#include <mach/upmu_hw.h>

#include "lcm_drv.h"
#include "mt8193_bridge.h"

#define FRAME_WIDTH		1024
#define FRAME_HEIGHT		600

/* Named by order in the stock power-up; which rail each one feeds is unknown. */
#define GPIO_PANEL_EN1		(GPIO48 | 0x80000000)
#define GPIO_PANEL_EN2		(GPIO57 | 0x80000000)
#define GPIO_PANEL_EN3		(GPIO118 | 0x80000000)
#define GPIO_PANEL_RST		(GPIO119 | 0x80000000)

struct bridge_step {
	u16 reg;
	u32 clear;	/* ~0 writes "set" without reading first */
	u32 set;
	u16 delay_us;
};

#define SET(reg, val, us)		{ reg, ~0U, val, us }
#define UPDATE(reg, clear, set, us)	{ reg, clear, set, us }

static const struct bridge_step bridge_on[] = {
	/* LVDS power domain up */
	SET(0x110c, 0x7, 200),
	SET(0x1108, 0x1, 200),
	SET(0x110c, 0x6, 200),
	SET(0x110c, 0x2, 5000),
	/* clocks and PLLs */
	SET(0x044c, 0x1, 0),
	UPDATE(0x134c, 0x7c000000, 0x4d300982, 0),
	UPDATE(0x1254, 0xf, 0x104, 200),
	SET(0x1318, 0x32215000, 0),
	SET(0x131c, 0x000410d0, 200),
	SET(0x131c, 0x000410c0, 0),
	UPDATE(0x134c, 0, 0x80000000, 200),
	UPDATE(0x1318, 0x8800, 0, 200),
	UPDATE(0x1320, 0x400, 0, 200),
	UPDATE(0x1320, 0x800400, 0, 200),
	/* timing generator: 1344 x 628 total */
	SET(0x045c, 0x7, 0),
	SET(0x0400, 0x0, 0),
	SET(0x0408, 0x04000000, 0),
	SET(0x041c, 0x00104000, 0),
	SET(0x0424, 0x02740540, 0),
	SET(0x0428, 0x0003000a, 0),
	SET(0x0430, 0x00a504a4, 0),
	SET(0x0434, 0x00100267, 0),
	SET(0x0438, 0x00100267, 0),
	SET(0x0420, 0x0002053e, 0),
	SET(0x0454, 0x1, 0),
	SET(0x0458, 0x2, 0),
	SET(0x0400, 0x8000, 0),
	/* LVDS transmitter */
	SET(0x0820, 0x7, 0),
	SET(0x0818, 0x0, 0),
	SET(0x0820, 0x7, 0),
	SET(0x081c, 0x80000000, 0),
	SET(0x082c, 0x3, 0),
	UPDATE(0x1310, 0xfa000000, 0, 200),
	SET(0x1320, 0x300, 0),
	SET(0x1310, 0x00c7e000, 0),
	SET(0x1314, 0x0, 1000),
	SET(0x0818, 0x80000007, 0),
	/* restart the FIFO */
	SET(0x0404, 0x000a0040, 200),
	SET(0x0404, 0x00020040, 0),
};

static const struct bridge_step bridge_off[] = {
	UPDATE(0x1310, 0, 0xfa000000, 200),
	SET(0x0818, 0x0, 0),
	SET(0x0820, 0x0, 0),
	SET(0x0400, 0x0, 0),
	SET(0x045c, 0x0, 0),
	UPDATE(0x1320, 0, 0x800000, 200),
	UPDATE(0x1320, 0, 0x800400, 200),
	UPDATE(0x1318, 0, 0x8800, 200),
	UPDATE(0x134c, 0x80000000, 0, 200),
	SET(0x044c, 0x0, 0),
	/* LVDS power domain down */
	SET(0x110c, 0x6, 200),
	SET(0x110c, 0x7, 200),
	SET(0x1108, 0x0, 200),
	SET(0x110c, 0x5, 5000),
};

static LCM_UTIL_FUNCS lcm_util;

static void bridge_run(const struct bridge_step *step, unsigned int count)
{
	const struct bridge_step *end = step + count;
	u32 val;

	for (; step < end; step++) {
		val = 0;
		if (step->clear != ~0U && mt8193_i2c_read(step->reg, &val))
			val = 0;
		mt8193_i2c_write(step->reg, (val & ~step->clear) | step->set);
		if (step->delay_us >= 1000)
			lcm_util.mdelay(step->delay_us / 1000);
		else if (step->delay_us)
			lcm_util.udelay(step->delay_us);
	}
}

static void panel_gpio(unsigned int pin, unsigned int level)
{
	mt_set_gpio_mode(pin, GPIO_MODE_00);
	mt_set_gpio_dir(pin, GPIO_DIR_OUT);
	mt_set_gpio_out(pin, level ? GPIO_OUT_ONE : GPIO_OUT_ZERO);
}

static void lcm_set_util_funcs(const LCM_UTIL_FUNCS *util)
{
	memcpy(&lcm_util, util, sizeof(lcm_util));
}

static void lcm_get_params(LCM_PARAMS *params)
{
	memset(params, 0, sizeof(*params));

	params->type = LCM_TYPE_DPI;
	/* Stock says serial DBI, never uses it, and this kernel would start it too early. */
	params->ctrl = LCM_CTRL_NONE;
	params->width = FRAME_WIDTH;
	params->height = FRAME_HEIGHT;

	params->dpi.mipi_pll_clk_ref = 0x20000000;
	params->dpi.mipi_pll_clk_div1 = 0;
	params->dpi.mipi_pll_clk_div2 = 0;
	params->dpi.dpi_clk_div = 4;
	params->dpi.dpi_clk_duty = 2;

	params->dpi.clk_pol = LCM_POLARITY_RISING;
	params->dpi.de_pol = LCM_POLARITY_RISING;
	params->dpi.vsync_pol = LCM_POLARITY_FALLING;
	params->dpi.hsync_pol = LCM_POLARITY_FALLING;

	params->dpi.hsync_pulse_width = 10;
	params->dpi.hsync_back_porch = 155;
	params->dpi.hsync_front_porch = 155;
	params->dpi.vsync_pulse_width = 3;
	params->dpi.vsync_back_porch = 13;
	params->dpi.vsync_front_porch = 12;

	params->dpi.format = LCM_DPI_FORMAT_RGB888;
	params->dpi.rgb_order = LCM_COLOR_ORDER_RGB;
	params->dpi.i2x_en = 1;
	params->dpi.io_driving_current = LCM_DRIVING_CURRENT_2MA;
}

static void lcm_init(void)
{
	bridge_run(bridge_on, ARRAY_SIZE(bridge_on));
	lcm_util.mdelay(30);

	/* panel supply: voltage select, then enable */
	pmic_config_interface((U32)DIGLDO_CON29, 6, 0x7, 5);
	pmic_config_interface((U32)DIGLDO_CON8, 1, 0x1, 15);

	panel_gpio(GPIO_PANEL_EN1, 1);
	panel_gpio(GPIO_PANEL_EN2, 1);
	panel_gpio(GPIO_PANEL_EN3, 1);
	lcm_util.mdelay(10);

	panel_gpio(GPIO_PANEL_RST, 1);
	lcm_util.mdelay(30);
	panel_gpio(GPIO_PANEL_RST, 0);
	lcm_util.mdelay(50);
	panel_gpio(GPIO_PANEL_RST, 1);
	lcm_util.mdelay(50);
}

static void lcm_suspend(void)
{
	panel_gpio(GPIO_PANEL_EN1, 0);
	panel_gpio(GPIO_PANEL_EN2, 0);
	panel_gpio(GPIO_PANEL_EN3, 0);
	lcm_util.mdelay(10);

	bridge_run(bridge_off, ARRAY_SIZE(bridge_off));
}

/* The bootloader passes this name on the kernel command line. */
LCM_DRIVER kd070d23_wsvga_lvds_mt8193_lcm_drv = {
	.name = "kd070d23-40na-a16",
	.set_util_funcs = lcm_set_util_funcs,
	.get_params = lcm_get_params,
	.init = lcm_init,
	.suspend = lcm_suspend,
	.resume = lcm_init,
};
