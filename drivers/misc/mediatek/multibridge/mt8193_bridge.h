#ifndef __MT8193_BRIDGE_H__
#define __MT8193_BRIDGE_H__

#include <linux/types.h>

int mt8193_i2c_read(u16 addr, u32 *data);
int mt8193_i2c_write(u16 addr, u32 data);

#endif
