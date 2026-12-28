package local.tb9707f.audio;

import android.app.Activity;
import android.media.AudioAttributes;
import android.media.AudioDeviceInfo;
import android.media.AudioFormat;
import android.media.AudioTrack;
import android.os.Bundle;
import android.util.Log;
import android.widget.Button;

public final class SpeakerTest extends Activity {
    // TB-9707F primary mixer declares 48 kHz stereo PCM16.
    private static final int RATE = 48000;
    private static final String TAG = "Y700Audio";
    private AudioTrack track;
    private Button button;
    private final Runnable sample = this::poll;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        button = new Button(this);
        button.setText("Test left, right, then stereo at current media volume");
        button.setOnClickListener(v -> startTest());
        setContentView(button);
    }

    private void startTest() {
        // Two seconds per routing case, so a 1 Hz host probe can sample each twice.
        int frames = RATE * 2;
        short[] pcm = new short[frames * 3 * 2];
        for (int i = 0; i < frames * 3; i++) {
            // A 1 kHz measurement tone at -24 dBFS, no system gain changes.
            short s = (short) (Short.MAX_VALUE * Math.pow(10, -24.0 / 20)
                    * Math.sin(2 * Math.PI * 1000 * i / RATE));
            if (i / frames != 1) pcm[2 * i] = s;
            if (i / frames != 0) pcm[2 * i + 1] = s;
        }
        track = new AudioTrack.Builder()
                .setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).build())
                .setAudioFormat(new AudioFormat.Builder().setSampleRate(RATE)
                    .setChannelMask(AudioFormat.CHANNEL_OUT_STEREO)
                    .setEncoding(AudioFormat.ENCODING_PCM_16BIT).build())
                .setTransferMode(AudioTrack.MODE_STATIC).setBufferSizeInBytes(pcm.length * 2).build();
        if (track.write(pcm, 0, pcm.length) != pcm.length) {
            release();
            button.setText("PCM write failed");
            return;
        }
        button.setEnabled(false);
        track.play();
        poll();
    }

    private void poll() {
        if (track == null) return;
        int head = track.getPlaybackHeadPosition();
        AudioDeviceInfo route = track.getRoutedDevice();
        String result = "Frames " + head + " speaker "
                + (route != null && route.getType() == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER);
        Log.i(TAG, result);
        if (track.getPlayState() != AudioTrack.PLAYSTATE_PLAYING || head >= track.getBufferSizeInFrames()) {
            release();
            button.setText(result + "\nTap to repeat");
            return;
        }
        button.setText(result);
        button.postDelayed(sample, 1000); // 1 Hz observation cadence above.
    }

    private void release() {
        button.removeCallbacks(sample);
        if (track != null) track.release();
        track = null;
        button.setEnabled(true);
    }

    @Override protected void onPause() {
        release();
        super.onPause();
    }
}
