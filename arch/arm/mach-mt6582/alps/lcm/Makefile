include $(srctree)/drivers/misc/mediatek/Makefile.custom

ccflags-y += -I$(srctree)/drivers/misc/mediatek/multibridge

obj-y   +=  mt65xx_lcm_list.o
obj-$(CONFIG_MTK_MT8193_BRIDGE) += kd070d23_wsvga_lvds_mt8193.o
ifneq ($(CONFIG_MTK_MT8193_BRIDGE),y)
obj-y   +=  otm8019a_wvga_dsi_vdo_dijing.o
obj-y   +=  otm8018b_wvga_dsi_vdo_dijing.o
obj-y   +=  nt35512_wvga_dsi_vdo_txd.o
endif
