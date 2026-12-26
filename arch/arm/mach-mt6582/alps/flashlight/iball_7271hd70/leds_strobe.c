/*
 * Camera light of the iBall Slide 3G 7271-HD70: one LED, on or off, GPIO 65.
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License version 2 as
 * published by the Free Software Foundation.
 */

#include <linux/errno.h>
#include <linux/jiffies.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/types.h>
#include <linux/uaccess.h>
#include <linux/workqueue.h>

#include <mach/mt_gpio.h>
#include <mach/mt_typedefs.h>

#include "kd_camera_hw.h"
#include "kd_flashlight.h"

#define GPIO_CAMERA_LIGHT	(GPIO65 | 0x80000000)

static DEFINE_MUTEX(light_lock);
static bool light_open;
static int light_timeout_ms;

static void light_set(bool on)
{
	mt_set_gpio_out(GPIO_CAMERA_LIGHT, on ? GPIO_OUT_ONE : GPIO_OUT_ZERO);
}

static void light_expired(struct work_struct *work)
{
	light_set(false);
}

static DECLARE_DELAYED_WORK(light_off_work, light_expired);

static int light_ioctl(MUINT32 cmd, MUINT32 arg)
{
	/* the camera files leave the flash alone unless it is a constant or a peak LED */
	const int type = FLASHLIGHT_LED_CONSTANT;

	switch (cmd) {
	case FLASHLIGHTIOC_G_FLASHTYPE:
		return copy_to_user((void __user *)arg, &type, sizeof(type)) ? -EFAULT : 0;
	case FLASH_IOC_SET_TIME_OUT_TIME_MS:
		light_timeout_ms = arg;
		return 0;
	case FLASH_IOC_SET_DUTY:
	case FLASH_IOC_SET_STEP:
		return 0;	/* the LED has one brightness */
	case FLASH_IOC_SET_ONOFF:
		cancel_delayed_work_sync(&light_off_work);
		light_set(arg == 1);
		if (arg == 1 && light_timeout_ms > 0)
			schedule_delayed_work(&light_off_work,
					      msecs_to_jiffies(light_timeout_ms));
		return 0;
	default:
		return -EPERM;
	}
}

static int light_open_device(void *arg)
{
	int ret = 0;

	mutex_lock(&light_lock);
	if (light_open) {
		ret = -EBUSY;
	} else {
		light_open = true;
		light_timeout_ms = 1000;
		mt_set_gpio_mode(GPIO_CAMERA_LIGHT, GPIO_MODE_00);
		mt_set_gpio_dir(GPIO_CAMERA_LIGHT, GPIO_DIR_OUT);
		light_set(false);
	}
	mutex_unlock(&light_lock);
	return ret;
}

static int light_release(void *arg)
{
	mutex_lock(&light_lock);
	cancel_delayed_work_sync(&light_off_work);
	if (light_open)
		light_set(false);
	light_open = false;
	mutex_unlock(&light_lock);
	return 0;
}

static FLASHLIGHT_FUNCTION_STRUCT light_functions = {
	light_open_device,
	light_release,
	light_ioctl
};

MUINT32 constantFlashlightInit(PFLASHLIGHT_FUNCTION_STRUCT *functions)
{
	if (functions)
		*functions = &light_functions;
	return 0;
}

/* Called by the ISP driver at frame start; nothing to do for this LED. */
ssize_t strobe_VDIrq(void)
{
	return 0;
}
EXPORT_SYMBOL(strobe_VDIrq);
