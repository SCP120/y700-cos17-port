package com.oplus.ocs.camera.producer.info;

import android.Manifest;
import android.content.Context;
import android.content.pm.PackageManager;
import android.hardware.camera2.CameraAccessException;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraManager;
import android.os.Build;
import android.util.Log;
import java.util.HashMap;
import java.util.Map;

final class LensDiscovery {
    // Only called when the SDK returned null for the private lens role.
    static int resolve(Context context, CameraManager manager, String id) {
        if (!"tb9707f".equals(Build.DEVICE) || !"com.oplus.camera".equals(context.getPackageName())
                || context.checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            return -1;
        }
        try {
            Map<String, CameraCharacteristics> cameras = new HashMap<>();
            Map<String, int[]> types = new HashMap<>();
            for (String key : manager.getCameraIdList()) {
                cameras.put(key, manager.getCameraCharacteristics(key));
                types.put(key, null);
            }
            // fallback rejects the pair if either lens advertises the OEM key.
            int role = Tb9707fCameraRoles.fallback(context, cameras, types).getOrDefault(id, -1);
            Log.i("Y700Roles", "Camera " + id + " resolved role " + role);
            return role;
        } catch (CameraAccessException | IllegalArgumentException | SecurityException e) {
            Log.w("Y700Roles", "Camera discovery unavailable", e);
            return -1;
        }
    }
}
