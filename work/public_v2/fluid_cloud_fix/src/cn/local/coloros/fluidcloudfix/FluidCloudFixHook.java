package cn.local.coloros.fluidcloudfix;

import android.content.ContentResolver;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.Bundle;
import android.os.CancellationSignal;
import android.os.OperationCanceledException;
import android.util.Log;

import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

import de.robv.android.xposed.IXposedHookLoadPackage;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XposedBridge;
import de.robv.android.xposed.XposedHelpers;
import de.robv.android.xposed.callbacks.XC_LoadPackage;

/**
 * Unobfuscated, system-API-only Fluid Cloud tier unlock scoped strictly to
 * com.oplus.pantanal.ums (UMS) and com.oplus.metis (Metis).
 */
public final class FluidCloudFixHook implements IXposedHookLoadPackage {
    private static final String TAG = "ColorOSFluidFix";
    private static final String PKG_UMS = "com.oplus.pantanal.ums";
    private static final String PKG_METIS = "com.oplus.metis";
    private static final String APP_FEATURE_AUTHORITY =
        "com.oplus.customize.coreapp.configmanager.configprovider.AppFeatureProvider";
    private static final String APP_FEATURE_PATH = "/app_feature";
    private static final String[] DEFAULT_APP_FEATURE_COLUMNS = new String[] {
        "_id", "featurename", "parameters", "lists"
    };

    private static final Map<String, Boolean> PM_OVERRIDES;
    private static final Map<String, Boolean> OPLUS_OVERRIDES;
    private static final Set<String> BLOCKED_APP_FEATURES;
    private static final Set<String> LOGGED_HITS =
        Collections.newSetFromMap(new ConcurrentHashMap<String, Boolean>());

    static {
        Map<String, Boolean> pm = new HashMap<String, Boolean>();
        pm.put("oplus.software.support_gp.product_full", Boolean.TRUE);
        pm.put("oplus.software.support_gp.product_light", Boolean.FALSE);
        pm.put("oplus.software.support_gp.product_light_h", Boolean.FALSE);
        pm.put("oplus.software.support_fluid_entry", Boolean.TRUE);
        pm.put("oplus.software.fluid_replace_ntf", Boolean.TRUE);
        pm.put("oplus.software.support_lite_livealert", Boolean.FALSE);
        PM_OVERRIDES = Collections.unmodifiableMap(pm);

        Map<String, Boolean> oplus = new HashMap<String, Boolean>();
        oplus.put("oplus.software.support_fluid_entry", Boolean.TRUE);
        oplus.put("oplus.software.fluid_replace_ntf", Boolean.TRUE);
        oplus.put("oplus.software.support_lite_livealert", Boolean.FALSE);
        OPLUS_OVERRIDES = Collections.unmodifiableMap(oplus);

        Set<String> blocked = new HashSet<String>();
        blocked.add("oplus.software.launcher_assistantscreen.disable_seedling_card");
        blocked.add("oplus.software.launcher_assistantscreen.disable_seedling_container");
        blocked.add("com.oplus.assistantscreen.advice_disable");
        BLOCKED_APP_FEATURES = Collections.unmodifiableSet(blocked);
    }

    private static void log(String msg) {
        Log.i(TAG, msg);
        XposedBridge.log(TAG + " " + msg);
    }

    private static void logOnce(String proc, String api, String feature, String value) {
        String key = proc + "|" + api + "|" + feature;
        if (LOGGED_HITS.add(key)) {
            log("HIT proc=" + proc + " api=" + api + " feature=" + feature + " -> " + value);
        }
    }

    @Override
    public void handleLoadPackage(final XC_LoadPackage.LoadPackageParam lpparam) {
        final String pkg = lpparam.packageName;
        final boolean isUms = PKG_UMS.equals(pkg);
        final boolean isMetis = PKG_METIS.equals(pkg);
        if (!isUms && !isMetis) {
            return;
        }
        final String proc = lpparam.processName == null ? pkg : lpparam.processName;
        if (!SuiteGate.active()) {
            log("SKIP gate inactive pkg=" + pkg + " proc=" + proc + " (" + SuiteGate.describe() + ")");
            return;
        }

        int pmHooks = hookApplicationPackageManager(lpparam.classLoader, proc);
        int oplusHooks = isUms ? hookOplusFeatureConfigManager(lpparam.classLoader, proc) : 0;
        int crHooks = isUms ? hookAppFeatureContentResolver(proc) : 0;
        log("ACTIVE pkg=" + pkg + " proc=" + proc
            + " pmHooks=" + pmHooks + " oplusHooks=" + oplusHooks + " crHooks=" + crHooks);
    }

    private static int hookApplicationPackageManager(ClassLoader cl, final String proc) {
        int count = 0;
        Class<?> apmClass = XposedHelpers.findClassIfExists("android.app.ApplicationPackageManager", cl);
        if (apmClass == null) {
            log("WARN ApplicationPackageManager not found in proc=" + proc);
            return 0;
        }
        try {
            XposedHelpers.findAndHookMethod(apmClass, "hasSystemFeature", String.class,
                new XC_MethodHook() {
                    @Override
                    protected void beforeHookedMethod(MethodHookParam param) {
                        Object arg0 = param.args[0];
                        if (!(arg0 instanceof String)) {
                            return;
                        }
                        String name = (String) arg0;
                        Boolean override = PM_OVERRIDES.get(name);
                        if (override != null) {
                            logOnce(proc, "pm.hasSystemFeature(1)", name, override.toString());
                            param.setResult(override);
                        }
                    }
                });
            count++;
        } catch (Throwable e) {
            log("WARN hook pm.hasSystemFeature(String) failed: " + e.getClass().getSimpleName());
        }
        try {
            XposedHelpers.findAndHookMethod(apmClass, "hasSystemFeature", String.class, int.class,
                new XC_MethodHook() {
                    @Override
                    protected void beforeHookedMethod(MethodHookParam param) {
                        Object arg0 = param.args[0];
                        Object arg1 = param.args[1];
                        if (!(arg0 instanceof String) || !(arg1 instanceof Integer)) {
                            return;
                        }
                        if (((Integer) arg1).intValue() != 0) {
                            return;
                        }
                        String name = (String) arg0;
                        Boolean override = PM_OVERRIDES.get(name);
                        if (override != null) {
                            logOnce(proc, "pm.hasSystemFeature(2)", name, override.toString());
                            param.setResult(override);
                        }
                    }
                });
            count++;
        } catch (Throwable e) {
            log("WARN hook pm.hasSystemFeature(String,int) failed: " + e.getClass().getSimpleName());
        }
        return count;
    }

    private static int hookOplusFeatureConfigManager(ClassLoader cl, final String proc) {
        int count = 0;
        String[] classNames = new String[] {
            "com.oplus.content.OplusFeatureConfigManager",
            "com.heytap.addon.content.OplusFeatureConfigManager"
        };
        String[] methodNames = new String[] {
            "hasFeature",
            "hasFeatureIPC"
        };
        for (int i = 0; i < classNames.length; i++) {
            final String clsName = classNames[i];
            Class<?> cls = XposedHelpers.findClassIfExists(clsName, cl);
            if (cls == null) {
                continue;
            }
            for (int j = 0; j < methodNames.length; j++) {
                final String methodName = methodNames[j];
                try {
                    XposedHelpers.findAndHookMethod(cls, methodName, String.class,
                        new XC_MethodHook() {
                            @Override
                            protected void beforeHookedMethod(MethodHookParam param) {
                                Object arg0 = param.args[0];
                                if (!(arg0 instanceof String)) {
                                    return;
                                }
                                String name = (String) arg0;
                                Boolean override = OPLUS_OVERRIDES.get(name);
                                if (override != null) {
                                    logOnce(proc, clsName + "." + methodName, name, override.toString());
                                    param.setResult(override);
                                }
                            }
                        });
                    count++;
                } catch (Throwable ignored) {
                    // Optional wrapper method may not exist on every ROM/version.
                }
            }
        }
        return count;
    }

    private static int hookAppFeatureContentResolver(final String proc) {
        try {
            XposedHelpers.findAndHookMethod(
                ContentResolver.class,
                "query",
                Uri.class,
                String[].class,
                Bundle.class,
                CancellationSignal.class,
                new XC_MethodHook() {
                    @Override
                    protected void beforeHookedMethod(MethodHookParam param) {
                        Uri uri = (Uri) param.args[0];
                        if (uri == null
                            || !"content".equals(uri.getScheme())
                            || !APP_FEATURE_AUTHORITY.equals(uri.getAuthority())
                            || !APP_FEATURE_PATH.equals(uri.getPath())) {
                            return;
                        }
                        Bundle queryArgs = (Bundle) param.args[2];
                        if (queryArgs == null) {
                            return;
                        }
                        String selection = queryArgs.getString(ContentResolver.QUERY_ARG_SQL_SELECTION);
                        if (!"featurename=?".equals(selection)) {
                            return;
                        }
                        String[] selectionArgs = queryArgs.getStringArray(ContentResolver.QUERY_ARG_SQL_SELECTION_ARGS);
                        if (selectionArgs == null || selectionArgs.length != 1) {
                            return;
                        }
                        String feature = selectionArgs[0];
                        if (!BLOCKED_APP_FEATURES.contains(feature)) {
                            return;
                        }
                        CancellationSignal signal = (CancellationSignal) param.args[3];
                        if (signal != null) {
                            try {
                                signal.throwIfCanceled();
                            } catch (OperationCanceledException e) {
                                param.setThrowable(e);
                                return;
                            }
                        }
                        String[] projection = (String[]) param.args[1];
                        String[] cols = (projection != null && projection.length > 0)
                            ? projection
                            : DEFAULT_APP_FEATURE_COLUMNS;
                        logOnce(proc, "cr.query(app_feature)", feature, "empty_cursor");
                        param.setResult(new MatrixCursor(cols, 0));
                    }
                }
            );
            return 1;
        } catch (Throwable e) {
            log("WARN hook ContentResolver.query failed: " + e.getClass().getSimpleName());
            return 0;
        }
    }
}
