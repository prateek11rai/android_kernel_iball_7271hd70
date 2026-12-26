#include <linux/types.h>
#include <mach/mt_pm_ldo.h>
#include <cust_mag.h>


static struct mag_hw cust_mag_hw = {
    .i2c_num = 2,
    .direction = 5,                 /*!< stock has 6; turned like the motion sensor */
    .power_id = MT65XX_POWER_NONE,  /*!< LDO is not used */
    .power_vol= VOL_DEFAULT,        /*!< LDO is not used */
    .i2c_addr = {0x0E, 0},
};
struct mag_hw* get_cust_mag_hw(void) 
{
    return &cust_mag_hw;
}
