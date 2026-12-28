package com.oplus.ocs.camera.producer.info;

import android.Manifest;
import android.content.Context;
import android.content.pm.PackageManager;
import android.hardware.camera2.CameraCharacteristics;
import android.os.Build;

import java.util.Map;

/** Local role decisions for one authorized discovery pass. Never writes camera metadata. */
final class Tb9707fCameraRoles {
    private static final String TYPE_KEY = "com.oplus.supported.cameraid.type";
    // Media12 CameraCharacteristicsHelper.getCameraTypeByTypeId packed switch, offsets 70 and 67.
    private static final int REAR_MAIN = 0;
    private static final int FRONT_MAIN = 1;

    private Tb9707fCameraRoles() {}

    /** Call only with current, authorized wrapper snapshots and completed OEM lookups. */
    static Map<String, Integer> fallback(Context context,
            Map<String, CameraCharacteristics> cameras, Map<String, int[]> vendorTypes) {
        if (!eligible(Build.DEVICE, context.getPackageName(),
                context.checkSelfPermission(Manifest.permission.CAMERA), cameras, vendorTypes)) {
            return Map.of();
        }
        for (CameraCharacteristics camera : cameras.values()) {
            for (CameraCharacteristics.Key<?> key : camera.getKeys()) {
                // An advertised key with no value stays on the original OEM error path.
                if (TYPE_KEY.equals(key.getName())) return Map.of();
            }
        }
        return pair(cameras.get("0").get(CameraCharacteristics.LENS_FACING),
                cameras.get("1").get(CameraCharacteristics.LENS_FACING));
    }

    // Media12 ODM camera_unit_config lists exactly these two IDs, without assigning their roles.
    static boolean eligible(String device, String caller, int permission,
            Map<String, ?> cameras, Map<String, int[]> vendorTypes) {
        return "tb9707f".equals(device) && "com.oplus.camera".equals(caller)
                && permission == PackageManager.PERMISSION_GRANTED
                && cameras.size() == 2 && cameras.get("0") != null && cameras.get("1") != null
                && cameras.keySet().equals(vendorTypes.keySet())
                && vendorTypes.get("0") == null && vendorTypes.get("1") == null;
    }

    static Map<String, Integer> pair(Integer zero, Integer one) {
        if (zero == null || one == null) return Map.of();
        if (zero == CameraCharacteristics.LENS_FACING_BACK
                && one == CameraCharacteristics.LENS_FACING_FRONT) {
            return Map.of("0", REAR_MAIN, "1", FRONT_MAIN);
        }
        if (zero == CameraCharacteristics.LENS_FACING_FRONT
                && one == CameraCharacteristics.LENS_FACING_BACK) {
            return Map.of("0", FRONT_MAIN, "1", REAR_MAIN);
        }
        return Map.of();
    }

    /** Apply only to the SDK's local role integer after its original type read. */
    static int role(String id, int[] vendorValue, int originalRole, Map<String, Integer> fallback) {
        if (vendorValue != null || originalRole != -1 || id == null) return originalRole;
        return fallback.getOrDefault(id, originalRole);
    }
}
