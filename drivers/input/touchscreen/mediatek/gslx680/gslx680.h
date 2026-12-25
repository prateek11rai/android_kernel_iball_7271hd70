#ifndef __GSLX680_H__
#define __GSLX680_H__

#include <linux/types.h>

#define GSL_CONFIG_WORDS	512

struct gsl_fw_word {
	u32 offset;
	u32 val;
};

/* Layout shared with gsl_point_id.c. */
struct gsl_touch_info {
	int x[10];
	int y[10];
	int id[10];
	int finger_num;
};

unsigned int gsl_mask_tiaoping(void);
void gsl_alg_id_main(struct gsl_touch_info *cinfo);
void gsl_DataInit(unsigned int *conf);

#endif
