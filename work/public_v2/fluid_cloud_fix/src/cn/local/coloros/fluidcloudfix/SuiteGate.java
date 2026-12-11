package cn.local.coloros.fluidcloudfix;

import de.robv.android.xposed.XposedHelpers;

final class SuiteGate {
    private static String getProp(String key) {
        try {
            Object val = XposedHelpers.callStaticMethod(
                Class.forName("android.os.SystemProperties"),
                "get",
                key,
                "0"
            );
            return val == null ? "0" : String.valueOf(val);
        } catch (Throwable e) {
            return "0";
        }
    }

    static boolean active() {
        return "1".equals(getProp("sys.coloros_native_suite"))
            && "1".equals(getProp("sys.coloros_fluid_fix"));
    }

    static String describe() {
        return "suite=" + getProp("sys.coloros_native_suite")
            + ",fluid=" + getProp("sys.coloros_fluid_fix");
    }
}
