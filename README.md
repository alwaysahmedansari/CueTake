# CueTake — reaction-only camera (v0.1.0)

**Prototype / working name:** No name availability or trademark clearance performed. This is a new, independent Android app, not a modification of PromptFlow or AudioFlow.

## What it does

- Select a local video through Android's document picker. Preview it in a small window over the live front camera.
- Preview play/pause, seek to a cue point and adjust source volume.
- Tap **Start reaction**. The app pauses any source preview, starts CameraX recording of only the front camera, then requests source playback when CameraX reports its start event.
- Stop recording manually (the reaction may continue after the source ends). The source is not burned into the recorded file. The microphone is optional; use headphones or set source volume to zero to prevent the speaker from entering the mic.
- Saves MP4 to `Movies/CueTake/`, and approximate edit alignment notes (`.json`) to `Download/CueTake/` if the device allows MediaStore Downloads. Open the last take or copy notes within the current session.
- No screen recording, overlays over other apps, account, cloud, ads, Internet permission, video downloads or media upload. Use only material you own or have permission to use.

## Deploy (the four-file bootstrap)

1. Extract this ZIP into a **new** GitHub repository. Keep the four files and directory paths exactly as shown:

   ```
   README.md
   tools/build_app.py
   tools/test_app.py
   .github/workflows/android.yml
   ```

2. Push to `main` or run **CueTake Android** under Actions manually.
3. After the green build, download the `CueTake-debug-and-source` artifact. Extract it and install `CueTake-debug.apk` on an Android 10+ test phone. The APK is debug-signed, not a Play release.
4. Check `apk-info.txt`, `SHA256SUMS.txt` and the generated source archive as needed. The workflow does not push generated source back to your repository.

## Implementation

Native Java / Android, CameraX 1.4.2 (`Preview`, `VideoCapture`, `Recorder`) and Android `MediaPlayer` with a `TextureView`. The camera preview and playback are separate views. CameraX receives no source video stream. The recorder prefers 720p HD and falls back to SD; actual resolution and codec are device-selected. Android API 29–35, AGP 8.7.3, Gradle 8.9, Java 17. The source generator refuses to overwrite a nonempty directory. Android SDK / dependencies are installed in GitHub CI; no Gradle wrapper needed for its configured Gradle version.

The first release does not automatically composite/edit the source after recording. It is designed to import the two separate videos into an external editor. It also does not promise frame-accurate source alignment. `source_start_ms` is the chosen cue point; `estimated_playback_request_offset_ms` measures delay between the CameraX start callback and the playback request. Decoder and sensor latency may affect real alignment. `source_end_ms` is the observed player position at stop, and `reaction_duration_ms` comes from recorder statistics. JSON records if source playback failed. The source file stays where the user selected it; the note records the display name only.

## Local checks

```sh
python3 tools/test_app.py
python3 tools/build_app.py --output generated-app
# With JDK 17, Gradle 8.9, Android SDK 35 and Google Maven access:
gradle -p generated-app lintDebug assembleDebug
```

Host tests exercise actual Java timing state transitions, verify deterministic generation, no overwrite, manifest permissions and recording/display separation anchors, and parse Java syntax. They **do not** type-check Android APIs or replace the GitHub Android build. Only CI can verify compilation/lint/signing in the provided workflow. Device testing is required for hardware behavior.

## Phone smoke test (POCO C85 / Android 15)

Use a short self-created video with a distinctive visible countdown; headphones are recommended.

1. Launch, grant camera permission, grant or decline microphone (respect the permission decision). Choose a local MP4, verify playback appears over the front camera and the Play/Pause, seek, volume controls work. Seek to 3 seconds.
2. Start a take, react for 10 seconds, stop. Check that the source preview started from roughly 3 seconds after recording began. The final file must show **only the camera reaction**, never the overlay, title or controls; audio should be mic only (speaker pickup is possible if using speakers).
3. Open Gallery / Files → Movies → CueTake. Verify the take plays and its duration is plausible. Look for its JSON note in Downloads → CueTake; if unavailable use Copy sync notes before exiting the app. In another editor place source and reaction on separate tracks using the cue timing, then manually align to a known frame.
4. Repeat with microphone disabled, a portrait source, a source ending early, a second recording and an unsupported/corrupted video. Check errors do not crash the app. Press Home while recording; recording should stop and finalize, not continue invisibly. Deny/regrant camera permission and try again. Confirm the app works offline.
5. Report any crash, sync drift, visible overlay in the reaction, audio duplication, storage failure or recording stutter. Capture actual device resolution, duration, and approximate drift; do not assume HD or timing accuracy before testing.

## Limitations

- Android camera/decoder hardware concurrency, thermal behavior, storage and codec support vary. No actual phone or Android SDK available during bootstrap preparation. No claim that an APK has already built or passed phone tests.
- Only local videos chosen through Android's picker. No system overlays, stream capture, background or hidden recording. The media controls and record button are visible and recording stops when the activity leaves the foreground. Camera/mic access requires the user's permission. Speaker output is not digitally mixed but may be picked up acoustically.
- Front camera only, portrait UI. The captured video's aspect/framing can vary from the live cropped preview. The clip continues to record until stopped. Last-take controls are session-scoped; files remain accessible in Gallery/Files.
