/*
 * Camera power control for the iBall Slide 3G 7271-HD70.
 * Pins, voltages and order match the stock firmware (Android 4.2 and 4.4).
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License version 2 as
 * published by the Free Software Foundation.
 */

#include <linux/delay.h>
#include <linux/errno.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/string.h>

#include "kd_camera_hw.h"
#include "kd_imgsensor.h"
#include "kd_imgsensor_define.h"
#include "kd_camera_feature.h"

struct camera_pins {
	u32 reset;		/* low holds the sensor in reset */
	u32 powerdown;
	bool powerdown_on;	/* level while the camera is in use */
};

struct camera_supply {
	MT65XX_POWER ldo;
	MT65XX_POWER_VOLTAGE voltage;
};

struct camera_power {
	const char *name;
	struct camera_supply supply[4];
};

static const struct camera_power camera_power[] = {
	{ SENSOR_DRVNAME_OV5648_MIPI_RAW, {
		{ CAMERA_POWER_VCAM_D2, VOL_1800 },
		{ CAMERA_POWER_VCAM_A, VOL_2800 },
		{ CAMERA_POWER_VCAM_D, VOL_1500 },
		{ CAMERA_POWER_VCAM_A2, VOL_2800 } } },
	{ SENSOR_DRVNAME_SP2529_MIPI_YUV, {
		{ CAMERA_POWER_VCAM_A, VOL_2800 },
		{ CAMERA_POWER_VCAM_A2, VOL_1800 },
		{ CAMERA_POWER_VCAM_D2, VOL_2800 },
		{ CAMERA_POWER_VCAM_D, VOL_1800 } } },
	/* GC0329 and GC2035 */
	{ NULL, {
		{ CAMERA_POWER_VCAM_D2, VOL_1800 },
		{ CAMERA_POWER_VCAM_A, VOL_2800 },
		{ CAMERA_POWER_VCAM_D, VOL_1800 },
		{ CAMERA_POWER_VCAM_A2, VOL_2800 } } },
};

static const MT65XX_POWER camera_off_order[] = {
	CAMERA_POWER_VCAM_A, CAMERA_POWER_VCAM_A2,
	CAMERA_POWER_VCAM_D, CAMERA_POWER_VCAM_D2,
};

static void camera_pin(u32 pin, bool level)
{
	mt_set_gpio_mode(pin, GPIO_MODE_00);
	mt_set_gpio_dir(pin, GPIO_DIR_OUT);
	mt_set_gpio_out(pin, level ? GPIO_OUT_ONE : GPIO_OUT_ZERO);
}

static void camera_stop(const struct camera_pins *pins)
{
	mt_set_gpio_mode(pins->reset, GPIO_MODE_00);
	mt_set_gpio_mode(pins->powerdown, GPIO_MODE_00);
	mt_set_gpio_dir(pins->reset, GPIO_DIR_OUT);
	mt_set_gpio_dir(pins->powerdown, GPIO_DIR_OUT);
	mt_set_gpio_out(pins->reset, GPIO_OUT_ZERO);
	mt_set_gpio_out(pins->powerdown, !pins->powerdown_on);
}

static const struct camera_power *camera_find(const char *name)
{
	const struct camera_power *power = camera_power;

	while (power->name && strcmp(power->name, name))
		power++;
	return power;
}

int kdCISModulePowerOn(CAMERA_DUAL_CAMERA_SENSOR_ENUM SensorIdx,
		       char *currSensorName, BOOL On, char *mode_name)
{
	struct camera_pins pins[2] = {
		{ GPIO80 | 0x80000000, GPIO83 | 0x80000000, true },
		{ GPIO82 | 0x80000000, GPIO81 | 0x80000000, false },
	};
	const struct camera_pins *used = &pins[SensorIdx == DUAL_CAMERA_SUB_SENSOR];
	const struct camera_pins *other = &pins[SensorIdx != DUAL_CAMERA_SUB_SENSOR];
	const char *name = currSensorName ? currSensorName : "";
	const struct camera_power *power = camera_find(name);
	bool sp2529 = !strcmp(name, SENSOR_DRVNAME_SP2529_MIPI_YUV);
	int i;

	/* The GC2035 module on the back is powered down by a high level. */
	if (!strcmp(name, SENSOR_DRVNAME_GC2035MIPI_YUV))
		pins[0].powerdown_on = false;

	if (!On) {
		camera_stop(used);
		for (i = 0; i < ARRAY_SIZE(camera_off_order); i++)
			hwPowerDown(camera_off_order[i], mode_name);
		/* Without power the lines must not feed the sensors. */
		if (!used->powerdown_on)
			mt_set_gpio_out(used->powerdown, GPIO_OUT_ZERO);
		if (!other->powerdown_on)
			mt_set_gpio_out(other->powerdown, GPIO_OUT_ZERO);
		return 0;
	}

	for (i = 0; i < ARRAY_SIZE(power->supply); i++) {
		if (i)
			mdelay(10);
		if (!hwPowerOn(power->supply[i].ldo, power->supply[i].voltage,
			       mode_name)) {
			pr_err("camera: supply %d of %s failed\n", i, name);
			return -EIO;
		}
	}

	camera_pin(used->reset, false);
	mdelay(10);
	mt_set_gpio_out(used->reset, GPIO_OUT_ONE);
	mdelay(1);
	/* SP2529 modules use the power-down line the other way round. */
	camera_pin(used->powerdown, used->powerdown_on != sp2529);
	camera_stop(other);
	return 0;
}
EXPORT_SYMBOL(kdCISModulePowerOn);
