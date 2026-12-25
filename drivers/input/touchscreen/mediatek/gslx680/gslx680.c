/*
 * Silead GSLx680 touch controller on the MediaTek touch panel core.
 * The controller has no flash: its firmware is sent over I2C at every start.
 *
 * Based on Silead's mtk_gslX680.c.
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License version 2 as
 * published by the Free Software Foundation.
 */

#include <linux/delay.h>
#include <linux/err.h>
#include <linux/i2c.h>
#include <linux/input.h>
#include <linux/kthread.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/rtpm_prio.h>
#include <linux/sched.h>
#include <linux/wait.h>
#include <linux/workqueue.h>

#include <mach/eint.h>
#include <mach/mt_gpio.h>

#include <cust_eint.h>
#include <cust_gpio_usage.h>

#include "tpd.h"
#include "gslx680.h"
#include "gslx680_fw.h"

#define GSL_NAME		"gslX680"
#define GSL_I2C_BUS		0
#define GSL_I2C_ADDR		0x40
#define GPIO_CTP_POWER_PIN	(GPIO112 | 0x80000000)

#define GSL_MAX_ID		10
#define GSL_MAX_FINGERS		5
#define GSL_READ_CHUNK		8	/* I2C FIFO size */

#define GSL_RAW_MAX_X		1024
#define GSL_RAW_MAX_Y		600

#define GSL_REG_DATA		0x80
#define GSL_REG_HEALTH		0xb0
#define GSL_REG_ERROR		0xbc
#define GSL_REG_RESET		0xe0
#define GSL_REG_CLOCK		0xe4
#define GSL_REG_PAGE		0xf0
#define GSL_HEALTHY		0x5a5a5a5a

#define GSL_MONITOR_PERIOD	(2 * HZ)
#define FILTER_MAX		6

struct gsl_contact {
	u16 x;
	u16 y;
	bool down;
};

extern struct tpd_device *tpd;

static struct i2c_client *gsl_client;
static struct task_struct *gsl_thread;
static struct gsl_contact contacts[GSL_MAX_ID + 1];
static bool irq_pending;
static bool halted;
static unsigned int bad_health;

static DEFINE_MUTEX(chip_lock);
static DECLARE_WAIT_QUEUE_HEAD(irq_wait);

static void gsl_monitor(struct work_struct *work);
static DECLARE_DELAYED_WORK(monitor_work, gsl_monitor);

static int gsl_write8(u8 reg, u8 val)
{
	return i2c_smbus_write_i2c_block_data(gsl_client, reg, 1, &val);
}

static int gsl_write32(u8 reg, u32 val)
{
	__le32 raw = cpu_to_le32(val);

	return i2c_smbus_write_i2c_block_data(gsl_client, reg, sizeof(raw),
					      (u8 *)&raw);
}

static int gsl_read32(u8 reg, u32 *val)
{
	__le32 raw = 0;
	int ret;

	ret = i2c_smbus_read_i2c_block_data(gsl_client, reg, sizeof(raw),
					    (u8 *)&raw);
	if (ret < 0)
		return ret;
	*val = le32_to_cpu(raw);
	return 0;
}

static void gsl_reset_pin(int level)
{
	mt_set_gpio_mode(GPIO_CTP_RST_PIN, GPIO_MODE_00);
	mt_set_gpio_dir(GPIO_CTP_RST_PIN, GPIO_DIR_OUT);
	mt_set_gpio_out(GPIO_CTP_RST_PIN, level);
}

static void gsl_chip_stop(void)
{
	gsl_write8(GSL_REG_RESET, 0x88);
	msleep(20);
	gsl_write8(GSL_REG_CLOCK, 0x04);
	msleep(10);
	gsl_write32(GSL_REG_ERROR, 0);
	msleep(10);
}

static void gsl_chip_start(void)
{
	gsl_write32(GSL_REG_PAGE, 0x01fe1000);
	gsl_write32(0x04, 0x0000000f);
	msleep(20);
	gsl_write8(GSL_REG_RESET, 0x00);
	msleep(10);
}

static void gsl_clear_registers(void)
{
	gsl_write8(GSL_REG_RESET, 0x88);
	msleep(20);
	gsl_write8(GSL_REG_DATA, 0x01);
	msleep(5);
	gsl_write8(GSL_REG_CLOCK, 0x04);
	msleep(5);
	gsl_write8(GSL_REG_RESET, 0x00);
	msleep(20);
}

static int gsl_load_firmware(void)
{
	unsigned int i;
	int ret;

	for (i = 0; i < ARRAY_SIZE(gslx680_fw); i++) {
		ret = gsl_write32(gslx680_fw[i].offset, gslx680_fw[i].val);
		if (ret < 0) {
			dev_err(&gsl_client->dev, "firmware word %u: %d\n",
				i, ret);
			return ret;
		}
	}
	return 0;
}

static int gsl_chip_init(void)
{
	u8 page = 0;
	int ret;

	gsl_reset_pin(0);
	msleep(20);
	mt_set_gpio_out(GPIO_CTP_RST_PIN, GPIO_OUT_ONE);
	msleep(20);

	/* The first transfers after a reset may fail; only the last one counts. */
	i2c_smbus_read_i2c_block_data(gsl_client, GSL_REG_PAGE, 1, &page);
	msleep(2);
	gsl_write8(GSL_REG_PAGE, 0x12);
	msleep(2);
	ret = i2c_smbus_read_i2c_block_data(gsl_client, GSL_REG_PAGE, 1, &page);
	if (ret < 0)
		return ret;

	gsl_clear_registers();
	gsl_chip_stop();
	ret = gsl_load_firmware();
	if (ret < 0)
		return ret;
	gsl_chip_start();
	gsl_chip_stop();
	gsl_chip_start();
	gsl_DataInit(gslx680_config);
	return 0;
}

static bool gsl_chip_healthy(void)
{
	u32 val;

	return !gsl_read32(GSL_REG_HEALTH, &val) && val == GSL_HEALTHY;
}

/* Reloads the firmware when the controller stops responding properly. */
static void gsl_monitor(struct work_struct *work)
{
	mutex_lock(&chip_lock);
	if (!halted) {
		bad_health = gsl_chip_healthy() ? 0 : bad_health + 1;
		if (bad_health > 1) {
			dev_warn(&gsl_client->dev, "controller hung, reloading\n");
			gsl_chip_init();
			bad_health = 0;
		}
		schedule_delayed_work(&monitor_work, GSL_MONITOR_PERIOD);
	}
	mutex_unlock(&chip_lock);
}

static u16 gsl_smooth(u16 old, u16 now, u16 dist, bool moved, u16 worst)
{
	u16 step = moved ? dist : 0;

	if (worst <= 2 * FILTER_MAX)
		step /= 4;
	else if (worst <= 3 * FILTER_MAX)
		step /= 2;
	else if (worst <= 4 * FILTER_MAX)
		step = step * 3 / 4;

	return now > old ? old + step : old - step;
}

static void gsl_filter(struct gsl_contact *c, u16 x, u16 y)
{
	u16 dx = abs(x - c->x);
	u16 dy = abs(y - c->y);
	bool move_x = dx > FILTER_MAX;
	bool move_y = dy > FILTER_MAX;

	if (move_x && dy > FILTER_MAX / 3)
		move_y = true;
	if (move_y && dx > FILTER_MAX / 3)
		move_x = true;

	c->x = gsl_smooth(c->x, x, dx, move_x, max(dx, dy));
	c->y = gsl_smooth(c->y, y, dy, move_y, max(dx, dy));
}

/* Raw Y runs along the long side, from the far edge. */
static void gsl_report_contact(int id, const struct gsl_contact *c)
{
	int x = (GSL_RAW_MAX_Y + 1 - c->y) * TPD_RES_X / GSL_RAW_MAX_Y;
	int y = c->x * TPD_RES_Y / GSL_RAW_MAX_X;

	input_report_key(tpd->dev, BTN_TOUCH, 1);
	input_report_abs(tpd->dev, ABS_MT_TOUCH_MAJOR, 1);
	input_report_abs(tpd->dev, ABS_MT_POSITION_X,
			 clamp(x, 0, TPD_RES_X - 1));
	input_report_abs(tpd->dev, ABS_MT_POSITION_Y,
			 clamp(y, 0, TPD_RES_Y - 1));
	input_report_abs(tpd->dev, ABS_MT_TRACKING_ID, id);
	input_mt_sync(tpd->dev);
}

static int gsl_read_touches(struct gsl_touch_info *info)
{
	u8 raw[4 + GSL_MAX_FINGERS * 4] = { 0 };
	unsigned int len, off, i;
	int ret;

	ret = i2c_smbus_read_i2c_block_data(gsl_client, GSL_REG_DATA,
					    GSL_READ_CHUNK, raw);
	if (ret < 0)
		return ret;

	len = 4 + min_t(unsigned int, raw[0], GSL_MAX_FINGERS) * 4;
	for (off = GSL_READ_CHUNK; off < len; off += GSL_READ_CHUNK) {
		ret = i2c_smbus_read_i2c_block_data(gsl_client,
						    GSL_REG_DATA + off,
						    GSL_READ_CHUNK, raw + off);
		if (ret < 0)
			return ret;
	}

	for (i = 0; i < GSL_MAX_FINGERS; i++) {
		const u8 *p = raw + 4 + i * 4;

		info->y[i] = p[1] << 8 | p[0];
		info->x[i] = (p[3] & 0x0f) << 8 | p[2];
	}
	info->finger_num = raw[3] << 24 | raw[2] << 16 | raw[1] << 8 | raw[0];
	return 0;
}

static void gsl_report(void)
{
	struct gsl_touch_info info = { { 0 } };
	bool seen[GSL_MAX_ID + 1] = { false };
	unsigned int mask;
	int count, i;

	if (gsl_read_touches(&info) < 0)
		return;

	gsl_alg_id_main(&info);
	mask = gsl_mask_tiaoping();
	if (mask > 0 && mask < 0xffffffff) {
		gsl_write32(GSL_REG_PAGE, 0x0a);
		gsl_write32(0x08, mask);
	}

	count = min(info.finger_num & 0xff, GSL_MAX_FINGERS);
	for (i = 0; i < count; i++) {
		int id = info.id[i];

		if (id < 1 || id > GSL_MAX_ID)
			continue;
		if (!contacts[id].down) {
			contacts[id].x = info.x[i];
			contacts[id].y = info.y[i];
		}
		gsl_filter(&contacts[id], info.x[i], info.y[i]);
		gsl_report_contact(id, &contacts[id]);
		seen[id] = true;
	}
	for (i = 1; i <= GSL_MAX_ID; i++)
		contacts[i].down = seen[i];

	if (!count) {
		input_report_key(tpd->dev, BTN_TOUCH, 0);
		input_mt_sync(tpd->dev);
	}
	input_sync(tpd->dev);
}

static int gsl_thread_fn(void *unused)
{
	struct sched_param param = { .sched_priority = RTPM_PRIO_TPD };

	sched_setscheduler(current, SCHED_RR, &param);
	while (!kthread_should_stop()) {
		wait_event_interruptible(irq_wait,
					 irq_pending || kthread_should_stop());
		irq_pending = false;

		mutex_lock(&chip_lock);
		if (!halted)
			gsl_report();
		mutex_unlock(&chip_lock);
	}
	return 0;
}

static void gsl_irq(void)
{
	irq_pending = true;
	wake_up_interruptible(&irq_wait);
}

static int gsl_probe(struct i2c_client *client, const struct i2c_device_id *id)
{
	int ret;

	gsl_client = client;

	gsl_reset_pin(0);
	msleep(100);
	mt_set_gpio_mode(GPIO_CTP_POWER_PIN, GPIO_MODE_00);
	mt_set_gpio_dir(GPIO_CTP_POWER_PIN, GPIO_DIR_OUT);
	mt_set_gpio_out(GPIO_CTP_POWER_PIN, GPIO_OUT_ONE);
	msleep(100);
	gsl_reset_pin(1);

	mt_set_gpio_mode(GPIO_CTP_EINT_PIN, GPIO_CTP_EINT_PIN_M_EINT);
	mt_set_gpio_dir(GPIO_CTP_EINT_PIN, GPIO_DIR_IN);
	mt_set_gpio_pull_enable(GPIO_CTP_EINT_PIN, GPIO_PULL_ENABLE);
	mt_set_gpio_pull_select(GPIO_CTP_EINT_PIN, GPIO_PULL_UP);
	msleep(50);

	ret = gsl_chip_init();
	if (ret < 0) {
		dev_err(&client->dev, "controller did not start: %d\n", ret);
		return ret;
	}
	msleep(30);
	if (!gsl_chip_healthy())
		gsl_chip_init();

	gsl_thread = kthread_run(gsl_thread_fn, NULL, TPD_DEVICE);
	if (IS_ERR(gsl_thread))
		return PTR_ERR(gsl_thread);

	mt_eint_registration(CUST_EINT_TOUCH_PANEL_NUM,
			     EINTF_TRIGGER_RISING, gsl_irq, 1);
	mt_eint_unmask(CUST_EINT_TOUCH_PANEL_NUM);
	schedule_delayed_work(&monitor_work, GSL_MONITOR_PERIOD);

	tpd_load_status = 1;
	return 0;
}

static const struct i2c_device_id gsl_id[] = {
	{ GSL_NAME, 0 },
	{ }
};

static struct i2c_driver gsl_driver = {
	.driver = {
		.name = GSL_NAME,
		.suppress_bind_attrs = true,
	},
	.probe = gsl_probe,
	.id_table = gsl_id,
};

static struct i2c_board_info gsl_board_info __initdata = {
	I2C_BOARD_INFO(GSL_NAME, GSL_I2C_ADDR),
};

static int gsl_local_init(void)
{
	tpd_type_cap = 1;
	return i2c_add_driver(&gsl_driver);
}

static void gsl_suspend(struct early_suspend *h)
{
	if (!gsl_thread)
		return;

	mutex_lock(&chip_lock);
	halted = true;
	mt_eint_mask(CUST_EINT_TOUCH_PANEL_NUM);
	gsl_reset_pin(0);
	mutex_unlock(&chip_lock);
	cancel_delayed_work_sync(&monitor_work);
}

static void gsl_resume(struct early_suspend *h)
{
	if (!gsl_thread)
		return;

	mutex_lock(&chip_lock);
	gsl_reset_pin(1);
	msleep(20);
	gsl_chip_stop();
	gsl_chip_start();
	msleep(30);
	if (!gsl_chip_healthy())
		gsl_chip_init();
	gsl_DataInit(gslx680_config);
	memset(contacts, 0, sizeof(contacts));
	bad_health = 0;
	halted = false;
	mt_eint_unmask(CUST_EINT_TOUCH_PANEL_NUM);
	mutex_unlock(&chip_lock);
	schedule_delayed_work(&monitor_work, GSL_MONITOR_PERIOD);
}

static struct tpd_driver_t gsl_tpd_driver = {
	.tpd_device_name = GSL_NAME,
	.tpd_local_init = gsl_local_init,
	.suspend = gsl_suspend,
	.resume = gsl_resume,
};

/* Has to run before the I2C adapters register. */
static int __init gsl_board_init(void)
{
	return i2c_register_board_info(GSL_I2C_BUS, &gsl_board_info, 1);
}
arch_initcall(gsl_board_init);

static int __init gsl_init(void)
{
	return tpd_driver_add(&gsl_tpd_driver);
}
module_init(gsl_init);

MODULE_DESCRIPTION("Silead GSLx680 touch controller");
MODULE_LICENSE("GPL v2");
