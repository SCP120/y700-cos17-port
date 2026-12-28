package com.oplus.ocs.camera.producer.info;

import static android.hardware.camera2.CameraCharacteristics.LENS_FACING_BACK;
import static android.hardware.camera2.CameraCharacteristics.LENS_FACING_EXTERNAL;
import static android.hardware.camera2.CameraCharacteristics.LENS_FACING_FRONT;

import java.util.HashMap;
import java.util.Map;

public class Tb9707fCameraRolesTest {
    public static void main(String[] args) {
        // Frozen OEM type IDs from the EX01 packed switch. Android facing values are reversed.
        check(LENS_FACING_BACK, LENS_FACING_FRONT, Map.of("0", 0, "1", 1));
        check(LENS_FACING_FRONT, LENS_FACING_BACK, Map.of("0", 1, "1", 0));
        check(LENS_FACING_BACK, LENS_FACING_BACK, Map.of());
        check(LENS_FACING_FRONT, LENS_FACING_FRONT, Map.of());
        check(LENS_FACING_EXTERNAL, LENS_FACING_FRONT, Map.of());
        check(LENS_FACING_BACK, LENS_FACING_EXTERNAL, Map.of());
        check(null, LENS_FACING_FRONT, Map.of());
        check(LENS_FACING_BACK, null, Map.of());
        check(-1, LENS_FACING_FRONT, Map.of());
        var cameras = Map.of("0", "rear", "1", "front");
        var values = new HashMap<String, int[]>();
        values.put("0", null);
        values.put("1", null);
        String device = "tb9707f";
        String app = "com.oplus.camera";
        if (!Tb9707fCameraRoles.eligible(device, app, 0, cameras, values)
                || Tb9707fCameraRoles.eligible("other", app, 0, cameras, values)
                || Tb9707fCameraRoles.eligible(device, "other", 0, cameras, values)
                || Tb9707fCameraRoles.eligible(device, app, -1, cameras, values)
                || Tb9707fCameraRoles.eligible(device, app, 0, cameras, Map.of())
                || Tb9707fCameraRoles.eligible(device, app, 0, Map.of("0", "rear"), values)
                || Tb9707fCameraRoles.eligible(device, app, 0,
                        Map.of("0", "rear", "1", "front", "2", "aux"), values)) {
            throw new AssertionError("Wrong discovery scope");
        }
        var roles = Tb9707fCameraRoles.pair(LENS_FACING_BACK, LENS_FACING_FRONT);
        for (int[] original : new int[][] {{1}, {-1}, {}, {0, 1}}) {
            values.put("1", original);
            if (Tb9707fCameraRoles.eligible(device, app, 0, cameras, values)
                    || Tb9707fCameraRoles.role("0", original, -1, roles) != -1) {
                throw new AssertionError("Vendor metadata replaced");
            }
        }
        if (Tb9707fCameraRoles.role(null, null, -1, roles) != -1
                || Tb9707fCameraRoles.role("100", null, -1, roles) != -1
                || Tb9707fCameraRoles.role("1", null, -1, Map.of()) != -1
                || Tb9707fCameraRoles.role("0", null, 7, roles) != 7
                || Tb9707fCameraRoles.role("0", null, -1, roles) != 0
                || Tb9707fCameraRoles.role("1", null, -1, roles) != 1) {
            throw new AssertionError("Incorrect physical role");
        }
        System.out.println("PASS device, app, permission, topology, vendor precedence and lens roles");
    }

    private static void check(Integer zero, Integer one, Map<String, Integer> expected) {
        var actual = Tb9707fCameraRoles.pair(zero, one);
        if (!actual.equals(expected)) throw new AssertionError(zero + "/" + one + " produced " + actual);
    }
}
