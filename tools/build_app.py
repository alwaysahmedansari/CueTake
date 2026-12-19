#!/usr/bin/env python3
"""Generate the self-contained CueTake Android project (no upstream app needed)."""
from pathlib import Path
import argparse
import textwrap

FILES = {
    'settings.gradle': '''
        pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }
        dependencyResolutionManagement { repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS); repositories { google(); mavenCentral() } }
        rootProject.name = 'CueTake'
        include ':app'
    ''',
    'build.gradle': '''
        plugins { id 'com.android.application' version '8.7.3' apply false }
    ''',
    'gradle.properties': '''
        android.useAndroidX=true
        org.gradle.jvmargs=-Xmx2048m -Dfile.encoding=UTF-8
    ''',
    'app/build.gradle': '''
        plugins { id 'com.android.application' }
        android {
            namespace 'com.cuetake.app'
            compileSdk 35
            defaultConfig {
                applicationId 'com.cuetake.app'
                minSdk 29
                targetSdk 35
                versionCode 1
                versionName '0.1.0'
            }
            compileOptions { sourceCompatibility JavaVersion.VERSION_17; targetCompatibility JavaVersion.VERSION_17 }
        }
        dependencies {
            implementation 'androidx.activity:activity:1.10.1'
            implementation 'androidx.camera:camera-camera2:1.4.2'
            implementation 'androidx.camera:camera-lifecycle:1.4.2'
            implementation 'androidx.camera:camera-video:1.4.2'
            implementation 'androidx.camera:camera-view:1.4.2'
        }
    ''',
    'app/src/main/AndroidManifest.xml': '''
        <?xml version="1.0" encoding="utf-8"?>
        <manifest xmlns:android="http://schemas.android.com/apk/res/android">
            <uses-permission android:name="android.permission.CAMERA" />
            <uses-permission android:name="android.permission.RECORD_AUDIO" />
            <uses-feature android:name="android.hardware.camera" android:required="false" />
            <uses-feature android:name="android.hardware.camera.front" android:required="true" />
            <uses-feature android:name="android.hardware.microphone" android:required="false" />
            <application android:allowBackup="false" android:label="CueTake" android:icon="@drawable/ic_app" android:theme="@style/AppTheme" android:supportsRtl="true">
                <activity android:name=".MainActivity" android:exported="true" android:screenOrientation="portrait">
                    <intent-filter>
                        <action android:name="android.intent.action.MAIN"/>
                        <category android:name="android.intent.category.LAUNCHER"/>
                    </intent-filter>
                </activity>
            </application>
        </manifest>
    ''',
    'app/src/main/res/values/styles.xml': '''
        <resources>
            <style name="AppTheme" parent="android:style/Theme.Material.NoActionBar">
                <item name="android:fontFamily">sans</item>
                <item name="android:windowActionModeOverlay">true</item>
                <item name="android:windowBackground">#101316</item>
                <item name="android:statusBarColor">#101316</item>
                <item name="android:navigationBarColor">#101316</item>
                <item name="android:windowLightStatusBar">false</item>
                <item name="android:windowLightNavigationBar">false</item>
                <item name="android:colorAccent">#80E7C3</item>
            </style>
        </resources>
    ''',
    'app/src/main/res/drawable/ic_app.xml': '''
        <vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="48dp" android:height="48dp" android:viewportWidth="48" android:viewportHeight="48">
            <path android:fillColor="#101316" android:pathData="M0,0h48v48h-48z" />
            <path android:fillColor="#80E7C3" android:pathData="M9,14h30v20h-30z M16,9h16v3h-16z" />
            <path android:fillColor="#101316" android:pathData="M20,18l10,6l-10,6z" />
        </vector>
    ''',
    'app/src/main/java/com/cuetake/app/TakeTiming.java': '''
        package com.cuetake.app;
        /** A monotonic, callback-based alignment estimate, not frame-accurate timecode. */
        final class TakeTiming {
            enum State { ARMED, RECORDING, STOPPING, FINISHED }
            State state = State.ARMED;
            final long sourceStartMs;
            long recordingStartNs = -1, playRequestNs = -1, stopRequestNs = -1;
            long sourceEndMs = -1;
            TakeTiming(long sourceStartMs) {
                if (sourceStartMs < 0) throw new IllegalArgumentException("negative cue point");
                this.sourceStartMs = sourceStartMs;
            }
            boolean onRecordingStarted(long ns) {
                if (state != State.ARMED) return false;
                requireNonnegative(ns);
                recordingStartNs = ns; state = State.RECORDING; return true;
            }
            void onPlaybackRequested(long ns) {
                if (state != State.RECORDING || playRequestNs >= 0 || ns < recordingStartNs) throw new IllegalStateException("invalid playback event");
                playRequestNs = ns;
            }
            boolean requestStop(long ns, long positionMs) {
                if (state != State.ARMED && state != State.RECORDING) return false;
                requireNonnegative(ns);
                if (recordingStartNs >= 0 && ns < recordingStartNs) throw new IllegalArgumentException("stop before start");
                stopRequestNs = ns; sourceEndMs = Math.max(sourceStartMs, positionMs); state = State.STOPPING; return true;
            }
            void finish() { state = State.FINISHED; }
            long estimatedPlaybackOffsetMs() { return playRequestNs < 0 || recordingStartNs < 0 ? -1 : (playRequestNs - recordingStartNs) / 1_000_000L; }
            private static void requireNonnegative(long ns) { if (ns < 0) throw new IllegalArgumentException("negative monotonic time"); }
        }
    ''',
    'host-tests/TimingTest.java': '''
        package com.cuetake.app;
        public final class TimingTest {
            static int assertions;
            static void check(boolean value) { assertions++; if (!value) throw new AssertionError("check " + assertions); }
            public static void main(String[] args) {
                TakeTiming t = new TakeTiming(1250);
                check(t.state == TakeTiming.State.ARMED);
                check(t.estimatedPlaybackOffsetMs() == -1);
                check(t.onRecordingStarted(1_000_000_000L));
                check(!t.onRecordingStarted(1_100_000_000L));
                t.onPlaybackRequested(1_035_000_000L);
                check(t.estimatedPlaybackOffsetMs() == 35);
                check(t.requestStop(2_000_000_000L, 2200));
                check(!t.requestStop(2_100_000_000L, 2300));
                check(t.sourceStartMs == 1250 && t.sourceEndMs == 2200);
                t.finish(); check(t.state == TakeTiming.State.FINISHED);
                TakeTiming cancelled = new TakeTiming(500);
                check(cancelled.requestStop(100, 0));
                check(!cancelled.onRecordingStarted(200));
                check(cancelled.sourceEndMs == 500 && cancelled.estimatedPlaybackOffsetMs() == -1);
                cancelled.finish(); check(!cancelled.requestStop(300, 500));
                try { new TakeTiming(-1); throw new AssertionError(); } catch (IllegalArgumentException expected) { assertions++; }
                System.out.println("Timing checks passed: " + assertions);
            }
        }
    ''',
}

# MainActivity is appended below as a separate template in this same bootstrap file.
FILES['app/src/main/java/com/cuetake/app/MainActivity.java'] = r'''
package com.cuetake.app;

import android.Manifest;
import android.annotation.SuppressLint;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ContentValues;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.graphics.SurfaceTexture;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.media.AudioAttributes;
import android.media.MediaPlayer;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.view.Gravity;
import android.view.Surface;
import android.view.TextureView;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.SeekBar;
import android.widget.TextView;
import android.widget.Toast;
import androidx.activity.ComponentActivity;
import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.camera.core.CameraSelector;
import androidx.camera.core.Preview;
import androidx.camera.lifecycle.ProcessCameraProvider;
import androidx.camera.video.FallbackStrategy;
import androidx.camera.video.MediaStoreOutputOptions;
import androidx.camera.video.PendingRecording;
import androidx.camera.video.Quality;
import androidx.camera.video.QualitySelector;
import androidx.camera.video.Recorder;
import androidx.camera.video.Recording;
import androidx.camera.video.VideoCapture;
import androidx.camera.video.VideoRecordEvent;
import androidx.camera.view.PreviewView;
import androidx.core.content.ContextCompat;
import com.google.common.util.concurrent.ListenableFuture;
import org.json.JSONObject;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.Arrays;
import java.util.Date;
import java.util.Locale;

public final class MainActivity extends ComponentActivity {
    private static final int BG = 0xff101316, PANEL = 0xff20262b, TEXT = 0xfff4f6f7;
    private static final int MUTED = 0xffb5c1c8, ACCENT = 0xff80e7c3, RED = 0xffff716f;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private PreviewView cameraPreview;
    private FrameLayout overlay;
    private TextureView sourceTexture;
    private TextView placeholder, status, sourceLabel, sourceClock, takeClock;
    private Button pick, play, camera, mic, record, review, copy;
    private SeekBar seek, volume;
    private ProcessCameraProvider provider;
    private VideoCapture<Recorder> capture;
    private MediaPlayer player;
    private Surface sourceSurface;
    private Uri sourceUri, lastVideo;
    private String sourceName = "", lastSync = "", takeName = "";
    private int durationMs, lastSourceMs, restorePositionMs;
    private boolean playerReady, cameraReady, cameraLoading, seeking, scrubbing, ended;
    private boolean micWanted = true, takeHasMic;
    private boolean recordingPending, stopping, playbackFailed;
    private float sourceVolume = 0.7f;
    private Recording recording;
    private TakeTiming timing;
    private ActivityResultLauncher<String[]> permissions, picker;
    private final Runnable ticker = new Runnable() {
        @Override public void run() {
            updateClocks(); handler.postDelayed(this, 200);
        }
    };

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        getWindow().setStatusBarColor(BG); getWindow().setNavigationBarColor(BG);
        permissions = registerForActivityResult(new ActivityResultContracts.RequestMultiplePermissions(), result -> {
            if (hasCamera()) startCamera(); else setStatus("Camera access is needed. Tap Enable camera to retry.");
            if (!hasMic()) micWanted = false;
            refresh();
        });
        picker = registerForActivityResult(new ActivityResultContracts.OpenDocument(), uri -> {
            if (uri == null) return;
            try { getContentResolver().takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION); }
            catch (SecurityException ignored) { /* Temporary access still works for this session. */ }
            loadSource(uri, 0);
        });
        if (state != null) {
            String raw = state.getString("source");
            if (raw != null) { sourceUri = Uri.parse(raw); sourceName = state.getString("name", "Video"); }
            restorePositionMs = state.getInt("position", 0);
            lastSync = state.getString("sync", "");
            String output = state.getString("output"); if (output != null) lastVideo = Uri.parse(output);
            micWanted = state.getBoolean("mic", true);
        }
        buildUi();
        if (hasCamera()) startCamera();
        else setStatus("Tap Enable camera to begin.");
        handler.post(ticker);
    }

    private void buildUi() {
        LinearLayout root = new LinearLayout(this); root.setOrientation(LinearLayout.VERTICAL); root.setBackgroundColor(BG);
        root.setOnApplyWindowInsetsListener((v, insets) -> {
            if (Build.VERSION.SDK_INT >= 30) {
                android.graphics.Insets bars = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                v.setPadding(bars.left, bars.top, bars.right, bars.bottom);
            } else v.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(), insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            return insets;
        });
        LinearLayout header = new LinearLayout(this); header.setGravity(Gravity.CENTER_VERTICAL); header.setPadding(dp(16), dp(10), dp(16), dp(10));
        TextView title = label("CueTake", 22, TEXT, true); header.addView(title, new LinearLayout.LayoutParams(0, -2, 1));
        takeClock = label("00:00", 16, ACCENT, true); header.addView(takeClock);
        root.addView(header, new LinearLayout.LayoutParams(-1, -2));
        FrameLayout stage = new FrameLayout(this); stage.setBackgroundColor(0xff080a0b);
        root.addView(stage, new LinearLayout.LayoutParams(-1, 0, 1));
        cameraPreview = new PreviewView(this); cameraPreview.setImplementationMode(PreviewView.ImplementationMode.COMPATIBLE); cameraPreview.setScaleType(PreviewView.ScaleType.FILL_CENTER);
        stage.addView(cameraPreview, new FrameLayout.LayoutParams(-1, -1));
        overlay = new FrameLayout(this); overlay.setBackground(shape(0xff070909, 14)); overlay.setClipToOutline(true);
        stage.addView(overlay, new FrameLayout.LayoutParams(dp(260), dp(147), Gravity.TOP | Gravity.CENTER_HORIZONTAL));
        FrameLayout.LayoutParams op = (FrameLayout.LayoutParams) overlay.getLayoutParams(); op.topMargin = dp(12); overlay.setLayoutParams(op);
        // Both views use texture-backed previews. Only CameraX's camera use case is recorded.
        sourceTexture = new TextureView(this); overlay.addView(sourceTexture, new FrameLayout.LayoutParams(-1, -1, Gravity.CENTER));
        placeholder = label("Choose a video to watch", 14, MUTED, false); placeholder.setGravity(Gravity.CENTER); placeholder.setPadding(dp(12), 0, dp(12), 0);
        overlay.addView(placeholder, new FrameLayout.LayoutParams(-1, -1));
        sourceTexture.setSurfaceTextureListener(new TextureView.SurfaceTextureListener() {
            @Override public void onSurfaceTextureAvailable(SurfaceTexture texture, int w, int h) { if (sourceUri != null) preparePlayer(); }
            @Override public void onSurfaceTextureSizeChanged(SurfaceTexture texture, int w, int h) { fitSource(); }
            @Override public boolean onSurfaceTextureDestroyed(SurfaceTexture texture) { if (busy()) stopTake(); releasePlayer(); return true; }
            @Override public void onSurfaceTextureUpdated(SurfaceTexture texture) { }
        });
        TextView notice = label("CAMERA ONLY  •  SOURCE NOT RECORDED", 11, TEXT, true); notice.setPadding(dp(10), dp(5), dp(10), dp(5)); notice.setBackground(shape(0xb5101316, 8));
        FrameLayout.LayoutParams np = new FrameLayout.LayoutParams(-2, -2, Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL); np.bottomMargin = dp(8); stage.addView(notice, np);
        LinearLayout controls = new LinearLayout(this); controls.setOrientation(LinearLayout.VERTICAL); controls.setPadding(dp(12), dp(10), dp(12), dp(10)); controls.setBackgroundColor(BG);
        root.addView(controls, new LinearLayout.LayoutParams(-1, -2));
        LinearLayout sourceRow = new LinearLayout(this); sourceRow.setGravity(Gravity.CENTER_VERTICAL);
        sourceLabel = label(sourceName.isEmpty() ? "No video selected" : sourceName, 14, TEXT, true); sourceLabel.setSingleLine(true); sourceLabel.setEllipsize(android.text.TextUtils.TruncateAt.END);
        sourceRow.addView(sourceLabel, new LinearLayout.LayoutParams(0, -2, 1));
        sourceClock = label("00:00 / 00:00", 12, MUTED, false); sourceRow.addView(sourceClock); controls.addView(sourceRow);
        seek = new SeekBar(this); seek.setMax(1); seek.setContentDescription("Source video cue position"); controls.addView(seek, new LinearLayout.LayoutParams(-1, dp(36)));
        seek.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override public void onStartTrackingTouch(SeekBar s) { scrubbing = true; pauseSource(); }
            @Override public void onProgressChanged(SeekBar s, int progress, boolean user) { if (user) sourceClock.setText(format(progress) + " / " + format(durationMs)); }
            @Override public void onStopTrackingTouch(SeekBar s) { scrubbing = false; if (playerReady && !busy()) seekTo(s.getProgress()); }
        });
        LinearLayout actions = row(); pick = button("Choose video", PANEL, TEXT, () -> picker.launch(new String[]{"video/*"})); play = button("Play", PANEL, TEXT, this::togglePlayback); mic = button("Mic on", PANEL, TEXT, this::toggleMic);
        addAction(actions, pick); addAction(actions, play); addAction(actions, mic); controls.addView(actions);
        LinearLayout audioRow = row(); TextView volLabel = label("Source volume", 12, MUTED, false); audioRow.addView(volLabel);
        volume = new SeekBar(this); volume.setMax(100); volume.setProgress(70); volume.setContentDescription("Source playback volume"); audioRow.addView(volume, new LinearLayout.LayoutParams(0, dp(34), 1)); controls.addView(audioRow);
        volume.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override public void onStartTrackingTouch(SeekBar s) { }
            @Override public void onStopTrackingTouch(SeekBar s) { }
            @Override public void onProgressChanged(SeekBar s, int p, boolean user) { sourceVolume = p / 100f; if (player != null && playerReady) player.setVolume(sourceVolume, sourceVolume); }
        });
        camera = button("Enable camera", PANEL, TEXT, () -> { if (hasCamera()) startCamera(); else permissions.launch(new String[]{Manifest.permission.CAMERA, Manifest.permission.RECORD_AUDIO}); });
        controls.addView(camera, new LinearLayout.LayoutParams(-1, dp(44)));
        record = button("Start reaction", ACCENT, BG, () -> { if (busy()) stopTake(); else startTake(); });
        LinearLayout.LayoutParams rp = new LinearLayout.LayoutParams(-1, dp(54)); rp.topMargin = dp(6); controls.addView(record, rp);
        status = label("Choose a source video", 12, MUTED, false); status.setPadding(0, dp(6), 0, dp(4)); status.setMinLines(2); controls.addView(status);
        LinearLayout output = row(); review = button("Open last take", PANEL, TEXT, this::openLast); copy = button("Copy sync notes", PANEL, TEXT, this::copySync); addAction(output, review); addAction(output, copy); controls.addView(output);
        setContentView(root); root.requestApplyInsets(); refresh();
    }

    private boolean hasCamera() { return ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED; }
    private boolean hasMic() { return ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED; }
    private boolean busy() { return recordingPending || recording != null || stopping; }
    @SuppressLint("MissingPermission") // hasCamera() is checked before binding.
    private void startCamera() {
        if (!hasCamera() || cameraReady || cameraLoading || isDestroyed()) return;
        cameraLoading = true; refresh(); setStatus("Starting front camera…");
        ListenableFuture<ProcessCameraProvider> future = ProcessCameraProvider.getInstance(this);
        future.addListener(() -> {
            cameraLoading = false;
            if (isDestroyed()) return;
            try {
                provider = future.get(); provider.unbindAll();
                Preview preview = new Preview.Builder().build(); preview.setSurfaceProvider(cameraPreview.getSurfaceProvider());
                Recorder recorder = new Recorder.Builder().setQualitySelector(QualitySelector.fromOrderedList(Arrays.asList(Quality.HD, Quality.SD), FallbackStrategy.lowerQualityOrHigherThan(Quality.SD))).build();
                capture = VideoCapture.withOutput(recorder);
                provider.bindToLifecycle(this, CameraSelector.DEFAULT_FRONT_CAMERA, preview, capture);
                cameraReady = true; setStatus(playerReady ? "Ready. Use headphones to keep source audio out of the mic." : "Choose a video to watch while recording.");
            } catch (Exception ex) { cameraReady = false; capture = null; setStatus("Front camera unavailable. Tap Enable camera to retry."); }
            refresh();
        }, ContextCompat.getMainExecutor(this));
    }

    private void loadSource(Uri uri, int position) {
        if (busy()) return;
        releasePlayer(); sourceUri = uri; sourceName = fileName(uri); restorePositionMs = Math.max(0, position); durationMs = 0; lastSourceMs = 0; ended = false;
        sourceLabel.setText(sourceName); placeholder.setVisibility(View.VISIBLE); placeholder.setText("Loading video…"); setStatus("Loading source video…");
        if (sourceTexture.isAvailable()) preparePlayer(); refresh();
    }
    private String fileName(Uri uri) {
        try (Cursor c = getContentResolver().query(uri, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (c != null && c.moveToFirst() && c.getString(0) != null) return c.getString(0);
        } catch (Exception ignored) { }
        return "Selected video";
    }
    private void preparePlayer() {
        if (sourceUri == null || !sourceTexture.isAvailable() || busy()) return;
        releasePlayer(); placeholder.setText("Loading video…"); placeholder.setVisibility(View.VISIBLE);
        final MediaPlayer p = new MediaPlayer(); player = p;
        try {
            sourceSurface = new Surface(sourceTexture.getSurfaceTexture()); p.setSurface(sourceSurface);
            p.setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_MOVIE).build());
            p.setDataSource(this, sourceUri); p.setVolume(sourceVolume, sourceVolume);
            p.setOnPreparedListener(mp -> {
                if (player != mp) return;
                playerReady = true; durationMs = Math.max(1, mp.getDuration()); seek.setMax(durationMs); ended = false;
                fitSource(); placeholder.setVisibility(View.GONE);
                if (restorePositionMs > 0) { int pos = Math.min(restorePositionMs, durationMs - 1); restorePositionMs = 0; seekTo(pos); }
                setStatus(cameraReady ? "Ready. Headphones recommended." : "Video ready. Enable camera to record."); updateClocks(); refresh();
            });
            p.setOnVideoSizeChangedListener((mp, w, h) -> { if (player == mp) fitSource(); });
            p.setOnSeekCompleteListener(mp -> { if (player == mp) { seeking = false; ended = false; updateClocks(); refresh(); } });
            p.setOnCompletionListener(mp -> { if (player == mp) { ended = true; lastSourceMs = durationMs; setStatus(busy() ? "Source ended. Stop when your reaction is finished." : "Source ended. Seek or press Play to restart."); updateClocks(); refresh(); } });
            p.setOnErrorListener((mp, what, extra) -> { if (player == mp) { playbackFailed = true; if (busy()) stopTake(); releasePlayer(); placeholder.setText("Cannot play this video"); placeholder.setVisibility(View.VISIBLE); setStatus("Unsupported or inaccessible video. Choose another file."); refresh(); } return true; });
            p.prepareAsync();
        } catch (Exception ex) { releasePlayer(); placeholder.setText("Cannot play this video"); placeholder.setVisibility(View.VISIBLE); setStatus("Video could not be opened."); refresh(); }
    }
    private void fitSource() {
        if (player == null || !playerReady || overlay.getWidth() == 0 || overlay.getHeight() == 0) return;
        int w = player.getVideoWidth(), h = player.getVideoHeight(); if (w <= 0 || h <= 0) return;
        float scale = Math.min((float) overlay.getWidth()/w, (float) overlay.getHeight()/h);
        int nw = Math.max(1, Math.round(w*scale)), nh = Math.max(1, Math.round(h*scale));
        FrameLayout.LayoutParams lp = (FrameLayout.LayoutParams) sourceTexture.getLayoutParams();
        if (lp.width != nw || lp.height != nh) { lp.width = nw; lp.height = nh; lp.gravity = Gravity.CENTER; sourceTexture.setLayoutParams(lp); }
    }
    private void releasePlayer() {
        playerReady = false; seeking = false;
        if (player != null) { player.release(); player = null; }
        if (sourceSurface != null) { sourceSurface.release(); sourceSurface = null; }
    }
    private int currentSource() {
        if (ended) return durationMs;
        if (playerReady && player != null) { try { lastSourceMs = player.getCurrentPosition(); } catch (IllegalStateException ignored) { } }
        return Math.max(0, lastSourceMs);
    }
    private boolean isPlaying() { try { return playerReady && player != null && player.isPlaying(); } catch (IllegalStateException ex) { return false; } }
    private void pauseSource() { if (isPlaying()) { try { player.pause(); } catch (IllegalStateException ignored) { } } }
    private void seekTo(int position) {
        if (!playerReady || player == null || busy()) return;
        seeking = true; ended = false; lastSourceMs = Math.max(0, Math.min(position, durationMs));
        try { player.seekTo(lastSourceMs, MediaPlayer.SEEK_CLOSEST); } catch (IllegalStateException ex) { seeking = false; setStatus("Could not seek video."); } refresh();
    }
    private void togglePlayback() {
        if (!playerReady || seeking || busy()) return;
        if (isPlaying()) pauseSource();
        else { try { if (ended || currentSource() >= durationMs - 50) { seekTo(0); setStatus("Cue reset. Tap Play to preview."); } else player.start(); } catch (IllegalStateException ex) { setStatus("Playback unavailable. Reopen the video."); } }
        refresh();
    }
    private void toggleMic() {
        if (busy()) return;
        if (!hasMic()) { micWanted = true; permissions.launch(new String[]{Manifest.permission.RECORD_AUDIO}); return; }
        micWanted = !micWanted; refresh();
    }

    @SuppressLint("MissingPermission") // Camera and microphone permissions are checked immediately before use.
    private void startTake() {
        if (busy() || !cameraReady || capture == null || !hasCamera() || !playerReady || seeking || player == null) return;
        pauseSource(); int position = currentSource();
        if (position >= durationMs - 50) { setStatus("Seek to an earlier cue before recording."); return; }
        takeName = "CueTake_" + new SimpleDateFormat("yyyyMMdd_HHmmss_SSS", Locale.US).format(new Date());
        takeHasMic = micWanted && hasMic(); timing = new TakeTiming(position); playbackFailed = false; recordingPending = true; stopping = false;
        refresh(); setStatus("Starting recording…");
        try {
            ContentValues values = new ContentValues(); values.put(MediaStore.Video.Media.DISPLAY_NAME, takeName + ".mp4"); values.put(MediaStore.Video.Media.MIME_TYPE, "video/mp4"); values.put(MediaStore.Video.Media.RELATIVE_PATH, Environment.DIRECTORY_MOVIES + "/CueTake");
            MediaStoreOutputOptions options = new MediaStoreOutputOptions.Builder(getContentResolver(), MediaStore.Video.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY)).setContentValues(values).build();
            PendingRecording pending = capture.getOutput().prepareRecording(this, options);
            if (takeHasMic) pending = pending.withAudioEnabled();
            // No compositor, screen capture, or source stream is connected to this recorder.
            recording = pending.start(ContextCompat.getMainExecutor(this), this::onRecordEvent);
        } catch (Exception ex) { recordingPending = false; stopping = false; recording = null; timing = null; setStatus("Could not start recording. Check permissions and storage."); refresh(); }
    }
    private void onRecordEvent(VideoRecordEvent event) {
        if (event instanceof VideoRecordEvent.Start) {
            recordingPending = false;
            if (timing != null && timing.onRecordingStarted(SystemClock.elapsedRealtimeNanos())) {
                if (playerReady && player != null && !stopping) {
                    try { timing.onPlaybackRequested(SystemClock.elapsedRealtimeNanos()); player.start(); setStatus("Recording reaction only. Source preview is not embedded."); }
                    catch (RuntimeException ex) { playbackFailed = true; stopTake(); }
                } else { playbackFailed = true; stopTake(); }
            }
            refresh();
        } else if (event instanceof VideoRecordEvent.Finalize) {
            VideoRecordEvent.Finalize fin = (VideoRecordEvent.Finalize) event;
            pauseSource(); int end = currentSource(); TakeTiming t = timing;
            if (t != null) { if (t.stopRequestNs < 0) t.requestStop(SystemClock.elapsedRealtimeNanos(), end); t.finish(); }
            recording = null; recordingPending = false; stopping = false; timing = null;
            Uri uri = fin.getOutputResults().getOutputUri();
            if (!fin.hasError() && uri != null && !Uri.EMPTY.equals(uri)) {
                lastVideo = uri;
                try {
                    JSONObject json = new JSONObject(); json.put("schema", 1); json.put("reaction_file", takeName+".mp4"); json.put("source_name", sourceName); json.put("source_start_ms", t == null ? -1 : t.sourceStartMs); json.put("source_end_ms", t == null ? -1 : t.sourceEndMs); json.put("estimated_playback_request_offset_ms", t == null ? -1 : t.estimatedPlaybackOffsetMs()); json.put("reaction_duration_ms", fin.getRecordingStats().getRecordedDurationNanos()/1_000_000L); json.put("microphone_recorded", takeHasMic); json.put("source_playback_failed", playbackFailed); json.put("alignment_note", "Approximate callback timing; align the first visible frame/audio manually for frame-accurate editing. Source video is not composited. Speaker playback may be picked up by the mic.");
                    lastSync = json.toString(2); boolean saved = saveNotes(takeName + ".json", lastSync);
                    setStatus(saved ? "Take saved in Movies/CueTake. Sync notes in Downloads/CueTake." : "Take saved. Copy sync notes if the JSON could not be saved.");
                } catch (Exception ex) { lastSync = ""; setStatus("Take saved; timing notes unavailable."); }
            } else { setStatus("Recording ended with error " + fin.getError() + ". Check gallery for any partial take."); }
            refresh();
        }
    }
    private void stopTake() {
        if (!busy() || stopping) return;
        stopping = true; pauseSource(); int end = currentSource();
        if (timing != null) timing.requestStop(SystemClock.elapsedRealtimeNanos(), end);
        if (recording != null) recording.stop();
        setStatus("Saving reaction…"); refresh();
    }
    private boolean saveNotes(String name, String content) {
        Uri uri = null;
        try {
            ContentValues v = new ContentValues(); v.put(MediaStore.Downloads.DISPLAY_NAME, name); v.put(MediaStore.Downloads.MIME_TYPE, "application/json"); v.put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS+"/CueTake"); v.put(MediaStore.Downloads.IS_PENDING, 1);
            uri = getContentResolver().insert(MediaStore.Downloads.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY), v); if (uri == null) return false;
            try (OutputStream os = getContentResolver().openOutputStream(uri)) { if (os == null) throw new IllegalStateException("No stream"); os.write(content.getBytes(StandardCharsets.UTF_8)); }
            ContentValues done = new ContentValues(); done.put(MediaStore.Downloads.IS_PENDING, 0); getContentResolver().update(uri, done, null, null); return true;
        } catch (Exception ex) { if (uri != null) { try { getContentResolver().delete(uri, null, null); } catch (Exception ignored) { } } return false; }
    }
    private void openLast() {
        if (lastVideo == null) return;
        try { Intent i = new Intent(Intent.ACTION_VIEW).setDataAndType(lastVideo, "video/mp4").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION); startActivity(i); }
        catch (Exception ex) { setStatus("Open Movies/CueTake in your gallery."); }
    }
    private void copySync() {
        if (lastSync.isEmpty()) return;
        ClipboardManager cb = (ClipboardManager)getSystemService(CLIPBOARD_SERVICE);
        if (cb != null) { cb.setPrimaryClip(ClipData.newPlainText("CueTake sync notes", lastSync)); Toast.makeText(this, "Sync notes copied", Toast.LENGTH_SHORT).show(); }
    }
    private void updateClocks() {
        if (seek == null) return;
        if (playerReady && !scrubbing && !seeking) { int pos = Math.min(durationMs, currentSource()); seek.setProgress(pos); sourceClock.setText(format(pos)+" / "+format(durationMs)); }
        else if (!playerReady) { sourceClock.setText("00:00 / 00:00"); seek.setProgress(0); }
        long elapsed = timing != null && timing.recordingStartNs >= 0 ? Math.max(0,(SystemClock.elapsedRealtimeNanos()-timing.recordingStartNs)/1_000_000L) : 0;
        takeClock.setText((busy()? "REC  ":"")+format(elapsed)); takeClock.setTextColor(busy()? RED:ACCENT);
        if (play != null && !busy()) play.setText(isPlaying() ? "Pause" : "Play");
    }
    private void refresh() {
        if (record == null || isDestroyed()) return;
        boolean active = busy(); pick.setEnabled(!active); play.setEnabled(!active && playerReady && !seeking); seek.setEnabled(!active && playerReady && !seeking); mic.setEnabled(!active); camera.setVisibility(cameraReady ? View.GONE : View.VISIBLE); camera.setEnabled(!active && !cameraLoading);
        mic.setText(micWanted && hasMic() ? "Mic on" : "Mic off");
        play.setText(isPlaying() ? "Pause" : "Play");
        record.setEnabled(active ? !stopping : cameraReady && hasCamera() && playerReady && !seeking);
        record.setText(stopping ? "Saving…" : active ? "Stop recording" : "Start reaction");
        record.setBackground(shape(active ? RED : ACCENT, 12)); record.setTextColor(BG);
        review.setEnabled(!active && lastVideo != null); copy.setEnabled(!active && !lastSync.isEmpty());
        for (Button b : new Button[]{pick, play, mic, camera, record, review, copy}) b.setAlpha(b.isEnabled() ? 1f : 0.48f);
    }
    private void setStatus(String text) { if (status != null && !isDestroyed()) status.setText(text); }
    @Override protected void onStop() { if (busy()) stopTake(); pauseSource(); super.onStop(); }
    @Override protected void onDestroy() { handler.removeCallbacks(ticker); if (busy()) stopTake(); releasePlayer(); super.onDestroy(); }
    @Override protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out); if (sourceUri != null) out.putString("source",sourceUri.toString()); out.putString("name",sourceName); out.putInt("position",currentSource()); out.putBoolean("mic",micWanted); out.putString("sync",lastSync); if (lastVideo != null) out.putString("output",lastVideo.toString());
    }
    private int dp(float n) { return Math.round(n*getResources().getDisplayMetrics().density); }
    private TextView label(String t, int size, int color, boolean bold) { TextView v = new TextView(this); v.setText(t); v.setTextSize(size); v.setTextColor(color); if (bold) v.setTypeface(Typeface.DEFAULT, Typeface.BOLD); return v; }
    private GradientDrawable shape(int color, int radius) { GradientDrawable d = new GradientDrawable(); d.setColor(color); d.setCornerRadius(dp(radius)); return d; }
    private LinearLayout row() { LinearLayout r = new LinearLayout(this); r.setOrientation(LinearLayout.HORIZONTAL); r.setGravity(Gravity.CENTER_VERTICAL); return r; }
    private Button button(String text,int bg,int color,Runnable click) { Button b = new Button(this); b.setText(text); b.setTextSize(13); b.setAllCaps(false); b.setTextColor(color); b.setTypeface(Typeface.DEFAULT,Typeface.BOLD); b.setBackground(shape(bg,10)); b.setPadding(dp(5),0,dp(5),0); b.setMinHeight(0); b.setMinimumHeight(0); b.setOnClickListener(v -> click.run()); return b; }
    private void addAction(LinearLayout row,Button b) { LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,dp(44),1); lp.setMargins(dp(2),dp(2),dp(2),dp(2)); row.addView(b,lp); }
    private String format(long ms) { long secs=Math.max(0,ms/1000); return String.format(Locale.US,"%02d:%02d",secs/60,secs%60); }
}
'''


def generate(destination: Path):
    # Refuse to overwrite any existing project, even accidentally.
    if destination.exists() and any(destination.iterdir()):
        raise SystemExit(f'Refusing to overwrite nonempty directory: {destination}')
    destination.mkdir(parents=True, exist_ok=True)
    for relative, content in sorted(FILES.items()):
        path = destination / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(content).lstrip('\n').rstrip() + '\n', encoding='utf-8')
    return len(FILES)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('generated-app'))
    args = parser.parse_args()
    print(f'Generated {generate(args.output)} source/build files at {args.output}')
