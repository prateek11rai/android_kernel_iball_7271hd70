/*
 * MediaTek MT8193 companion chip: register access and bus clock control.
 * Only the parts the DPI to LVDS path needs; no HDMI, NAND or debug nodes.
 *
 * Based on MediaTek's mt8193_iic.c and mt8193_ckgen.c.
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License version 2 as
 * published by the Free Software Foundation.
 */

#include <linux/delay.h>
#include <linux/earlysuspend.h>
#include <linux/i2c.h>
#include <linux/init.h>
#include <linux/kernel.h>
#include <linux/module.h>

#include <mach/mt_gpio.h>

#include "mt8193_bridge.h"

#define MT8193_NAME		"mtk-multibridge"
#define MT8193_I2C_BUS		0
#define MT8193_I2C_ADDR		0x1d
#define MT8193_I2C_KHZ		400

/* Selects the 26 MHz bus clock when high; muxed to its clock role while awake. */
#define MT8193_BUS_SWITCH_GPIO	(147 | 0x80000000)	/* the top bit marks a pin number */

#define REG_PLLGP_ANACFG0	0x134c
#define  PLLGP_PLL1_EN		BIT(31)
#define  PLLGP_NFIPLL_EN	BIT(1)
#define REG_PLLGP_ANACFG2	0x1354
#define  PLLGP_BIAS_EN		BIT(20)
#define REG_DCXO_ANACFG9	0x1388
#define  DCXO_BUS_CK_MASK	(0x7 << 9)
#define  DCXO_BUS_CK_32K	(0x3 << 9)

static struct i2c_client *mt8193_client;

int mt8193_i2c_read(u16 addr, u32 *data)
{
	struct i2c_client *client = mt8193_client;
	u8 buf[4] = { addr >> 8, addr & 0xff };
	int ret;

	if (!client)
		return -ENODEV;

	/* Combined write-then-read: reply length in the high byte of the count. */
	client->addr &= I2C_MASK_FLAG;
	client->timing = MT8193_I2C_KHZ;
	client->ext_flag = I2C_WR_FLAG;
	ret = i2c_master_send(client, (const char *)buf, (4 << 8) | 2);
	if (ret < 0) {
		dev_err(&client->dev, "read 0x%04x failed: %d\n", addr, ret);
		return ret;
	}

	*data = buf[3] << 24 | buf[2] << 16 | buf[1] << 8 | buf[0];
	return 0;
}
EXPORT_SYMBOL_GPL(mt8193_i2c_read);

int mt8193_i2c_write(u16 addr, u32 data)
{
	struct i2c_client *client = mt8193_client;
	u8 buf[6] = {
		addr >> 8, addr & 0xff,
		data >> 24, (data >> 16) & 0xff, (data >> 8) & 0xff, data & 0xff,
	};
	struct i2c_msg msg = {
		.len = sizeof(buf),
		.buf = buf,
		.timing = MT8193_I2C_KHZ,
	};
	int ret;

	if (!client)
		return -ENODEV;

	msg.addr = client->addr & I2C_MASK_FLAG;
	ret = i2c_transfer(client->adapter, &msg, 1);
	if (ret < 0) {
		dev_err(&client->dev, "write 0x%04x failed: %d\n", addr, ret);
		return ret;
	}
	return 0;
}
EXPORT_SYMBOL_GPL(mt8193_i2c_write);

#ifdef CONFIG_HAS_EARLYSUSPEND
static void mt8193_update(u16 addr, u32 clear, u32 set)
{
	u32 val;

	if (!mt8193_i2c_read(addr, &val))
		mt8193_i2c_write(addr, (val & ~clear) | set);
}

static void mt8193_early_suspend(struct early_suspend *h)
{
	mt8193_update(REG_PLLGP_ANACFG0, PLLGP_PLL1_EN, 0);
	msleep(5);
	mt8193_update(REG_PLLGP_ANACFG0, PLLGP_NFIPLL_EN, 0);
	msleep(1);
	mt8193_update(REG_PLLGP_ANACFG2, PLLGP_BIAS_EN, 0);
	msleep(1);

	mt_set_gpio_mode(MT8193_BUS_SWITCH_GPIO, GPIO_MODE_00);
	mt_set_gpio_dir(MT8193_BUS_SWITCH_GPIO, GPIO_DIR_OUT);
	mt_set_gpio_pull_enable(MT8193_BUS_SWITCH_GPIO, GPIO_PULL_ENABLE);
	mt_set_gpio_pull_select(MT8193_BUS_SWITCH_GPIO, GPIO_PULL_UP);
	mt_set_gpio_out(MT8193_BUS_SWITCH_GPIO, GPIO_OUT_ONE);
	mt8193_update(REG_DCXO_ANACFG9, DCXO_BUS_CK_MASK, DCXO_BUS_CK_32K);
	mt_set_gpio_out(MT8193_BUS_SWITCH_GPIO, GPIO_OUT_ZERO);
	msleep(50);
}

static void mt8193_late_resume(struct early_suspend *h)
{
	mt_set_gpio_out(MT8193_BUS_SWITCH_GPIO, GPIO_OUT_ONE);
	msleep(10);
	mt8193_update(REG_DCXO_ANACFG9, DCXO_BUS_CK_MASK, 0);
	mt_set_gpio_mode(MT8193_BUS_SWITCH_GPIO, GPIO_MODE_01);
	msleep(2);

	mt8193_update(REG_PLLGP_ANACFG2, 0, PLLGP_BIAS_EN);
	mt8193_update(REG_PLLGP_ANACFG0, 0, PLLGP_NFIPLL_EN);
	mt8193_update(REG_PLLGP_ANACFG0, 0, PLLGP_PLL1_EN);
	msleep(2);
}

/* Highest level: sleeps after the panel driver, wakes before it. */
static struct early_suspend mt8193_early_suspend_desc = {
	.level = 0xff,
	.suspend = mt8193_early_suspend,
	.resume = mt8193_late_resume,
};
#endif

static int mt8193_i2c_probe(struct i2c_client *client,
			    const struct i2c_device_id *id)
{
	mt8193_client = client;
#ifdef CONFIG_HAS_EARLYSUSPEND
	register_early_suspend(&mt8193_early_suspend_desc);
#endif
	dev_info(&client->dev, "MT8193 bridge ready\n");
	return 0;
}

static const struct i2c_device_id mt8193_i2c_id[] = {
	{ MT8193_NAME, 0 },
	{ }
};

static struct i2c_driver mt8193_i2c_driver = {
	.driver = {
		.name = MT8193_NAME,
		.suppress_bind_attrs = true,
	},
	.probe = mt8193_i2c_probe,
	.id_table = mt8193_i2c_id,
};

static struct i2c_board_info mt8193_board_info __initdata = {
	I2C_BOARD_INFO(MT8193_NAME, MT8193_I2C_ADDR),
};

/* Has to run before the I2C adapters register. */
static int __init mt8193_board_init(void)
{
	return i2c_register_board_info(MT8193_I2C_BUS, &mt8193_board_info, 1);
}
arch_initcall(mt8193_board_init);

static int __init mt8193_bridge_init(void)
{
	return i2c_add_driver(&mt8193_i2c_driver);
}
module_init(mt8193_bridge_init);

MODULE_DESCRIPTION("MediaTek MT8193 bridge");
MODULE_LICENSE("GPL v2");
