package com.oplus.ocs.camera.producer.info;

import android.app.Application;
import android.os.Build;
import android.util.Pair;
import java.util.LinkedList;

public final class PhotoSession {
    private static boolean target() {
        return "tb9707f".equals(Build.DEVICE) && "com.oplus.camera".equals(Application.getProcessName());
    }

    public static LinkedList<?> streams(LinkedList<?> original, String useCase) {
        if (!target() || (!"single_photo_case".equals(useCase) && !"front_single_photo_case".equals(useCase)) || original == null) return original;
        LinkedList<Object> result = new LinkedList<>();
        boolean preview = false, capture = false;
        for (Object item : original) {
            if (!(item instanceof Pair)) return original;
            Object type = ((Pair<?,?>) item).first;
            if ("preview".equals(type)) preview = true;
            else if ("capture".equals(type)) capture = true;
            else if ("raw_output".equals(type) || "raw16_output".equals(type)
                    || "capture_meta".equals(type)) continue;
            else return original;
            result.add(item);
        }
        // media14 requested both RAW roles on the same unavailable stream.
        return preview && capture && result.size()==2 ? result : original;
    }

    public static int mode(int requested) {
        // media14 logged the donor single-photo operation as 0x8001.
        return target() && requested == 0x8001
            ? android.hardware.camera2.params.SessionConfiguration.SESSION_REGULAR : requested;
    }
}
