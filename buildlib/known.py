"""Known exceptions and data tables for the SM-A346E build."""
from __future__ import annotations

from typing import NamedTuple


class KnownMissing(NamedTuple):
    reason: str
    date: str


# Documented, narrow exceptions for modules whose source is not shipped.
# The rule is enforced at run time: the failing path must be a dangling
# symlink whose target lies outside the module's shipped directory.  Any
# other failure stays fatal.
KNOWN_MISSING: dict[str, KnownMissing] = {
    'hbt_driver_cus/hbt_driver': KnownMissing(
        reason=('source not shipped in A346EXXSADYG1; Kbuild/Makefile are dangling symlinks to ../../hbt_driver'),
        date='2026-12-13',
    ),
}


class KnownInert(NamedTuple):
    reason: str
    date: str


# Differing-CRC symbols with no cross-module consumer.  They stay in the
# merged table; the conflict is logged, never silently resolved.
KNOWN_INERT_CONFLICTS: dict[str, KnownInert] = {
    'gt9896s_register_ext_module': KnownInert(
        'each touch variant defines and uses its own copy; no cross-module consumer',
        '2026-12-13',
    ),
    'gt9896s_unregister_ext_module': KnownInert(
        'each touch variant defines and uses its own copy; no cross-module consumer',
        '2026-12-13',
    ),
    'gt9896s_ts_irq_enable': KnownInert(
        'each touch variant defines and uses its own copy; no cross-module consumer',
        '2026-12-13',
    ),
    'lpm_dbg_plat_ops_register': KnownInert(
        'only device mtk-lpm-dbg-mt6877-legacy consumes it; v1 and v1-legacy share 0x53424dc1',
        '2026-12-13',
    ),
    'mtk_ccu_get_pdev': KnownInert(
        'mtkcam/ccusys sources reference it, but no built vendor .ko imports it (nm -u over all out/vendor .ko, checked 2026-12-13)',
        '2026-12-13',
    ),
    'mtk_ccu_da_to_va': KnownInert(
        'mtkcam/ccusys sources reference it, but no built vendor .ko imports it (nm -u over all out/vendor .ko, checked 2026-12-13)',
        '2026-12-13',
    ),
    'mtk_imgsys_probe': KnownInert(
        'ISP71/ISP8 alternative variants, both built; no UND consumer in any .ko; which variant ships is a dist decision, still OPEN',
        '2026-12-13',
    ),
    'mtk_imgsys_remove': KnownInert(
        'exported by the ISP variants; 0 UND consumers (nm -u over out/vendor and dist, checked 2026-12-13)',
        '2026-12-13',
    ),
    'mtk_imgsys_shutdown': KnownInert(
        'exported by the ISP variants; 0 UND consumers (nm -u over out/vendor and dist, checked 2026-12-13)',
        '2026-12-13',
    ),
    'mtk_imgsys_runtime_suspend': KnownInert(
        'exported by the ISP variants; 0 UND consumers (nm -u over out/vendor and dist, checked 2026-12-13)',
        '2026-12-13',
    ),
    'mtk_imgsys_runtime_resume': KnownInert(
        'exported by the ISP variants; 0 UND consumers (nm -u over out/vendor and dist, checked 2026-12-13)',
        '2026-12-13',
    ),
    'mtk_imgsys_main_power_ctrl': KnownInert(
        'exported by legacy/isp8 cmdq; 0 UND consumers (nm -u over out/vendor and dist, checked 2026-12-13)',
        '2026-12-13',
    ),
    'mtk_hcp_get_mem_info': KnownInert(
        'exported by legacy/isp8 hcp; 0 UND consumers (nm -u over out/vendor and dist, checked 2026-12-13)',
        '2026-12-13',
    ),
    'connsys_dedicated_log_path_apsoc_init': KnownInert(
        'wmt_drv and conninfra each define and use their own copy; no UND consumer',
        '2026-12-13',
    ),
    'connsys_dedicated_log_path_apsoc_deinit': KnownInert(
        'wmt_drv and conninfra each define and use their own copy; no UND consumer',
        '2026-12-13',
    ),
}


class KnownConflict(NamedTuple):
    drop_module: str
    keep_module: str
    symbol_crc: int
    evidence: str
    date: str


KNOWN_CONFLICTS: dict[str, KnownConflict] = {
    'gConEmiSize': KnownConflict(
        drop_module='../vendor/mediatek/kernel_modules/connectivity/wlan/core/gen4m_s1/wlan_drv_gen4m_6877',
        keep_module='../vendor/mediatek/kernel_modules/connectivity/common/wmt_drv',
        symbol_crc=0xF6499C27,
        evidence="every importing wlan_drv_gen4m_* .ko expects wmt_drv's CRC",
        date='2026-12-13',
    ),
}


class Conflict(NamedTuple):
    symbol: str
    module_a: str
    crc_a: str
    module_b: str
    crc_b: str


class ExpandedUnit(NamedTuple):
    """One M= unit that an upstream module entry is split into."""

    entry: str
    providers: tuple[str, ...]
    reason: str


MTKCAM = "../vendor/mediatek/kernel_modules/mtkcam"

# mtkcam's top Makefile builds one M= unit.  modpost then binds every ISP .ko
# to whichever of the duplicate providers it saw last (isp8), so isp71/7s/7sp
# get isp8 CRCs although their sub-Makefiles include and declare the legacy
# providers.  The Android build treats these as separate modules; so do we.
# Units are listed in build order; providers come before their consumers.
EXPANDED_MODULES: dict[str, tuple[str, tuple[ExpandedUnit, ...]]] = {
    MTKCAM: (
        'one M=mtkcam build binds every ISP to the last duplicate provider (isp8); the sub-Makefiles declare the legacy/isp8 split instead',
        (
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/cam_cal/src_v4l2/custom',
                (),
                'imgsensor declares this exact table',
            ),
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/ccusys',
                (),
                'mtk_ccuv; camsys and imgsensor import it, neither declares it',
            ),
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/imgsensor',
                ('../vendor/mediatek/kernel_modules/mtkcam/ccusys',),
                'declares cam_cal; also imports mtk_ccuv',
            ),
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/camsys',
                ('../vendor/mediatek/kernel_modules/mtkcam/ccusys',),
                'declares imgsensor; also imports mtk_ccuv',
            ),
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/imgsys/common',
                (),
                'mtk_imgsys_v4l2',
            ),
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/mtk-ipesys-me',
                (),
                'ipesys_me_* provider',
            ),
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/mtk-hcp/legacy',
                (),
                'legacy hcp provider',
            ),
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/mtk-hcp/isp8',
                (),
                'isp8 hcp provider',
            ),
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/img_frm_sync',
                (),
                'needed by cmdq/isp8 and mtk-dpe',
            ),
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/imgsys/imgsys/cmdq/legacy',
                (),
                'legacy cmdq provider',
            ),
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/imgsys/imgsys/cmdq/isp8',
                (),
                'isp8 cmdq provider',
            ),
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/imgsys/imgsys/isp71',
                (),
                'legacy ABI',
            ),
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/imgsys/imgsys/isp7s',
                (),
                'legacy ABI',
            ),
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/imgsys/imgsys/isp7sp',
                (),
                'legacy ABI',
            ),
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/imgsys/imgsys/isp8',
                (),
                'isp8 ABI',
            ),
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/mtk-aie',
                (),
                'mtk_aie* provider',
            ),
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/mtk-mae',
                (),
                'mtk_mae* provider',
            ),
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/mtk-dpe',
                (),
                'declares img_frm_sync + camsys',
            ),
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/mtk-pda',
                (),
                'declares camsys',
            ),
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/isp_pspm/isp_pspm_ioctl',
                (),
                'isp_pspm_ioctl',
            ),
            ExpandedUnit(
                '../vendor/mediatek/kernel_modules/mtkcam/scpsys/mtk-aov',
                (),
                'declares camsys + mtk-mae',
            ),
        ),
    ),
}


# Device .ko shipped in dist: dependency closure of the in-tree and vendor
# modules (101) plus the official samsung_device_modules list (33), minus
# mm/zsmalloc.ko because the in-tree copy ships (identical export CRCs,
# checked 2026-12-15).  The closure was computed read-only with nm -u
# against kernel_device_modules-6.6/Module.symvers, transitively.
DEVICE_MODULES: tuple[str, ...] = (
    'block/blk-sec-common.ko',
    'block/blk-sec-stats.ko',
    'block/blk-sec-wb.ko',
    'block/ssg.ko',
    'drivers/battery/charger/sec_mtk_charger/sec_mtk_charger.ko',
    'drivers/battery/charger/sm5451_charger/sm5451-charger.ko',
    'drivers/battery/common/sb_wireless.ko',
    'drivers/battery/common/sec-battery.ko',
    'drivers/battery/common/sec-direct-charger.ko',
    'drivers/battery/common/sec_pd.ko',
    'drivers/battery/core/sb-core.ko',
    'drivers/clk/mediatek/clk-common.ko',
    'drivers/clk/mediatek/clk-mt6877.ko',
    'drivers/cpufreq/cpufreq_limit.ko',
    'drivers/dma-buf/heaps/mtk_sec_heap.ko',
    'drivers/dma-buf/heaps/system_heap.ko',
    'drivers/dma/mediatek/mtk-uart-apdma.ko',
    'drivers/fingerprint/fingerprint.ko',
    'drivers/fingerprint/fingerprint_sysfs.ko',
    'drivers/gpu/drm/mediatek/mediatek_v2/mediatek-drm.ko',
    'drivers/gpu/drm/mediatek/mediatek_v2/mtk_disp_notify.ko',
    'drivers/gpu/drm/mediatek/mediatek_v2/mtk_panel_ext.ko',
    'drivers/gpu/drm/mediatek/mediatek_v2/mtk_sync.ko',
    'drivers/gpu/drm/mediatek/mml/mtk-mml.ko',
    'drivers/gpu/drm/panel/smcdsd_panel/panels/smcdsd_panel.ko',
    'drivers/gpu/mediatek/ged/ged.ko',
    'drivers/gpu/mediatek/gpu_bm/mtk_gpu_qos.ko',
    'drivers/gpu/mediatek/gpufreq/v2_legacy/mtk_gpufreq_early_init.ko',
    'drivers/gpu/mediatek/gpufreq/v2_legacy/mtk_gpufreq_mt6877.ko',
    'drivers/gpu/mediatek/gpufreq/v2_legacy/mtk_gpufreq_wrapper_legacy.ko',
    'drivers/gpu/mediatek/hal/mtk_gpu_hal.ko',
    'drivers/i3c/master/mtk-i3c-master-mt69xx.ko',
    'drivers/input/input_boost/input_booster_lkm.ko',
    'drivers/input/misc/hall/hall_ic.ko',
    'drivers/input/misc/hall/hall_ic_notifier.ko',
    'drivers/input/sec_input/sec_cmd.ko',
    'drivers/input/sec_input/sec_common_fn.ko',
    'drivers/input/sec_input/sec_input_notifier.ko',
    'drivers/input/sec_input/sec_tsp_dumpkey.ko',
    'drivers/input/sec_input/sec_tsp_log.ko',
    'drivers/input/touchscreen/goodix/berlin/goodix_ts_berlin.ko',
    'drivers/interconnect/mediatek/mmqos-common.ko',
    'drivers/knox/hdm/hdm.ko',
    'drivers/knox/kzt/kzt.ko',
    'drivers/knox/ngksm/ngksm.ko',
    'drivers/leds/leds-mt6360.ko',
    'drivers/leds/leds-mtk.ko',
    'drivers/memory/mediatek/emi_legacy/emi-dummy.ko',
    'drivers/memory/mediatek/emi_legacy/emi_legacy_v2/emi-mpu.ko',
    'drivers/memory/mediatek/emi_legacy/emi_legacy_v2/emi.ko',
    'drivers/memory/mediatek/mtk_dramc.ko',
    'drivers/memory/mtk-smi.ko',
    'drivers/misc/drb/dev_ril_bridge.ko',
    'drivers/misc/mediatek/aee/aed/aee_aed.ko',
    'drivers/misc/mediatek/aee/mrdump/mrdump.ko',
    'drivers/misc/mediatek/btif/common/btif_drv.ko',
    'drivers/misc/mediatek/ccci_util/ccci_util_lib.ko',
    'drivers/misc/mediatek/ccmni/ccmni.ko',
    'drivers/misc/mediatek/clkbuf/clkbuf.ko',
    'drivers/misc/mediatek/cm_mgr_legacy_v1/mtk_cm_mgr.ko',
    'drivers/misc/mediatek/cmdq/mailbox/cmdq-sec-drv.ko',
    'drivers/misc/mediatek/cmdq/mailbox/mtk-cmdq-drv-ext.ko',
    'drivers/misc/mediatek/conn_scp/connscp.ko',
    'drivers/misc/mediatek/connectivity/connadp.ko',
    'drivers/misc/mediatek/cpufreq_v2/src/CPU_DVFS.ko',
    'drivers/misc/mediatek/dvfsrc/mtk-dvfsrc-helper.ko',
    'drivers/misc/mediatek/eccci/ccci_auxadc.ko',
    'drivers/misc/mediatek/eccci/ccci_md_all.ko',
    'drivers/misc/mediatek/eem_v2/mediatek_eem.ko',
    'drivers/misc/mediatek/geniezone/gz-trusty/gz_ipc_mod.ko',
    'drivers/misc/mediatek/geniezone/gz-trusty/gz_trusty_mod.ko',
    'drivers/misc/mediatek/geniezone/gz_tz_system.ko',
    'drivers/misc/mediatek/i3c_i2c_wrap/mtk-i3c-i2c-wrap.ko',
    'drivers/misc/mediatek/iommu/iommu_debug.ko',
    'drivers/misc/mediatek/iommu/iommu_gz.ko',
    'drivers/misc/mediatek/leakage_table_v2/mediatek_static_power.ko',
    'drivers/misc/mediatek/mcupm/v2/mcupm.ko',
    'drivers/misc/mediatek/mddp/mddp.ko',
    'drivers/misc/mediatek/mdp/cmdq_helper_inf.ko',
    'drivers/misc/mediatek/mdp/mdp_drv_dummy.ko',
    'drivers/misc/mediatek/mdpm_v1/mtk_mdpm_v1.ko',
    'drivers/misc/mediatek/mmdebug/mtk-mmdebug-vcp-stub.ko',
    'drivers/misc/mediatek/mmdebug/mtk-mmdebug-vcp.ko',
    'drivers/misc/mediatek/mmdvfs/mtk-mmdvfs-debug.ko',
    'drivers/misc/mediatek/mmdvfs/mtk-mmdvfs-ftrace.ko',
    'drivers/misc/mediatek/mmp/src/mmprofile.ko',
    'drivers/misc/mediatek/mtk-interconnect/mtk-icc-core.ko',
    'drivers/misc/mediatek/mtprintk/mtk_printk_ctrl.ko',
    'drivers/misc/mediatek/pbm/mtk_pbm.ko',
    'drivers/misc/mediatek/performance/fpsgo_v3/mtk_fpsgo.ko',
    'drivers/misc/mediatek/performance/mtk_ioctl_powerhal.ko',
    'drivers/misc/mediatek/performance/mtk_perf_ioctl.ko',
    'drivers/misc/mediatek/performance/powerhal_cpu_ctrl/powerhal_cpu_ctrl.ko',
    'drivers/misc/mediatek/power_throttling/mtk_battery_oc_throttling.ko',
    'drivers/misc/mediatek/power_throttling/mtk_dynamic_loading_throttling.ko',
    'drivers/misc/mediatek/power_throttling/mtk_low_battery_throttling.ko',
    'drivers/misc/mediatek/power_throttling/pmic_lbat_service.ko',
    'drivers/misc/mediatek/power_throttling/pmic_lvsys_notify.ko',
    'drivers/misc/mediatek/ppm_v3/mtk_ppm_v3.ko',
    'drivers/misc/mediatek/qos/mtk_qos.ko',
    'drivers/misc/mediatek/rps/rps_perf.ko',
    'drivers/misc/mediatek/sched/cpufreq_sugov_ext.ko',
    'drivers/misc/mediatek/sched/scheduler.ko',
    'drivers/misc/mediatek/scp/rv/scp.ko',
    'drivers/misc/mediatek/sda/irq-dbg.ko',
    'drivers/misc/mediatek/smi/mtk-smi-dbg.ko',
    'drivers/misc/mediatek/sspm/v2/sspm.ko',
    'drivers/misc/mediatek/trusted_mem/trusted_mem.ko',
    'drivers/misc/mediatek/upower/Upower.ko',
    'drivers/misc/mediatek/vcp/rv_v2/vcp_status_v2.ko',
    'drivers/misc/mediatek/vmm/mtk-vmm-notifier-mt6991.ko',
    'drivers/misc/mediatek/vmm/mtk-vmm-notifier.ko',
    'drivers/misc/mediatek/vow/ver02/mtk-vow.ko',
    'drivers/mstdrv/mstdrv.ko',
    'drivers/muic/afc_gpio/muic_afc_gpio.ko',
    'drivers/muic/common/common_muic.ko',
    'drivers/muic/common/vt_muic/vt_muic.ko',
    'drivers/nfc/lsi/nfc_slsi_sec.ko',
    'drivers/pci/controller/pcie-mediatek-gen3.ko',
    'drivers/pinctrl/mediatek/pinctrl-mtk-common-v2_debug.ko',
    'drivers/pinctrl/mediatek/pinctrl-mtk-v2.ko',
    'drivers/regulator/s2mpb03/s2mpb03.ko',
    'drivers/remoteproc/mtk_ccu.ko',
    'drivers/remoteproc/mtk_ccu_mssv.ko',
    'drivers/rpmsg/mtk_rpmsg_mbox.ko',
    'drivers/samsung/debug/sec_debug.ko',
    'drivers/samsung/debug/sec_extra_info.ko',
    'drivers/samsung/pm/sec_pm_debug.ko',
    'drivers/samsung/pm/sec_thermistor/sec_thermistor.ko',
    'drivers/samsung/pm/sec_wakeup_cpu_allocator.ko',
    'drivers/samsung/sec_bootstat.ko',
    'drivers/samsung/sec_ext.ko',
    'drivers/samsung/sec_reboot.ko',
    'drivers/samsung/sec_reset.ko',
    'drivers/sensorhub/shub.ko',
    'drivers/sensorhub/utility/sensor_core.ko',
    'drivers/sensors_lego/isg5320a.ko',
    'drivers/soc/mediatek/devapc/device-apc-common-legacy.ko',
    'drivers/soc/mediatek/devapc/device-apc-common.ko',
    'drivers/soc/mediatek/mtk-dvfsrc.ko',
    'drivers/soc/mediatek/mtk-mbox.ko',
    'drivers/soc/mediatek/mtk-mmdvfs.ko',
    'drivers/soc/mediatek/mtk-scpsys.ko',
    'drivers/soc/mediatek/mtk_tinysys_ipi.ko',
    'drivers/soc/mediatek/scpsys-dummy.ko',
    'drivers/spmi/spmi-mtk-pmif.ko',
    'drivers/sti/abc/abc.ko',
    'drivers/sti/abc/abc_hub.ko',
    'drivers/tee/tui/tuihw-inf.ko',
    'drivers/tee/tui/tuihw.ko',
    'drivers/tee/tzdev/5/tzdev.ko',
    'drivers/tty/serial/8250/8250_mtk.ko',
    'drivers/ufs/ufs-mediatek-dbg.ko',
    'drivers/usb/common/vbus_notifier/vbus_notifier.ko',
    'drivers/usb/notify/usb_notifier.ko',
    'drivers/usb/notify/usb_notify_layer.ko',
    'drivers/usb/ss_function/usb_f_conn_gadget.ko',
    'drivers/usb/ss_function/usb_f_dm.ko',
    'drivers/usb/ss_function/usb_f_ss_mon_gadget.ko',
    'drivers/usb/typec/common/pdic_notifier_module.ko',
    'drivers/usb/typec/manager/if_cb_manager.ko',
    'drivers/usb/typec/manager/usb_typec_manager.ko',
    'drivers/vibrator/common/sec_vibrator.ko',
    'drivers/vibrator/common/vib_info/vibrator_vib_info.ko',
    'drivers/vibrator/imagis/isa1000_vibrator.ko',
    'mm/sec_mm/sec_mm.ko',
    'sound/soc/codecs/tfa9878/snd-soc-tfa98xx.ko',
    'sound/soc/codecs/tfa9878/snd-soc-tfa_sysfs.ko',
    'sound/soc/mediatek/common/mtk-afe-external.ko',
    'sound/soc/mediatek/common/mtk-btcvsd.ko',
    'sound/soc/mediatek/mt6877/mt6877-mt6359.ko',
    'sound/soc/mediatek/mt6877/snd-soc-mt6877-afe.ko',
    'sound/soc/mediatek/vow/mtk-scp-vow.ko',
    'sound/soc/samsung/sec_audio_sysfs.ko',
    'sound/soc/samsung/snd_debug_proc.ko',
)


# Symbols whose CRC proves which ISP provider family a .ko was linked against.
ISP_VARIANT_SYMBOLS: frozenset[str] = frozenset({
    'imgsys_cmdq_clearevent', 'imgsys_cmdq_init', 'imgsys_cmdq_release', 'imgsys_cmdq_sendtask',
    'imgsys_cmdq_streamoff', 'imgsys_cmdq_streamon', 'mtk_hcp_get_init_info', 'mtk_imgsys_mmdvfs_init',
    'mtk_imgsys_mmdvfs_uninit', 'mtk_imgsys_mmqos_init', 'mtk_imgsys_mmqos_uninit', 'mtk_imgsys_power_ctrl',
})


# Providers a module needs but does not declare in its own Makefile.
# (prefix under vendor/mediatek/kernel_modules, table, reason)
SUPPLEMENTARY_SYMBOLS: tuple[tuple[str, str, str], ...] = (
    (
        'connectivity/wlan/core/gen4m',
        'connectivity/common/Module.symvers',
        'gConEmiSize is exported by wmt_drv and not declared by the gen4m Makefile',
    ),
)


DIST_METADATA: tuple[tuple[str, str], ...] = (
    ('Image', 'arch/arm64/boot/Image'),
    ('Image.gz', 'arch/arm64/boot/Image.gz'),
    ('vmlinux', 'vmlinux'),
    ('System.map', 'System.map'),
    ('vmlinux.symvers', 'vmlinux.symvers'),
    ('modules.builtin', 'modules.builtin'),
    ('modules.builtin.modinfo', 'modules.builtin.modinfo'),
)
