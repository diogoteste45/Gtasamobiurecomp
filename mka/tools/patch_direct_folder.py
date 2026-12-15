#!/usr/bin/env python3
"""Enable an in-place game folder picker in the SDL activity (no launcher)."""
import argparse
import re
from pathlib import Path

def patch(root):
    java = root / "app/src/main/java/org/mka/armageddon/MKArmageddonActivity.java"
    if not java.is_file():
        java = root / "app/src/main/java/com/racas/shaolinmonks/ShaolinMonksActivity.java"
    s = java.read_text(encoding="utf-8")
    a = s.index("    private void askForGame() {")
    b = s.index("    //", a + 1)
    s = s[:a] + """    private static final int GAME_FOLDER_REQUEST = 0x8A12;
    private boolean choosingFolder;

    // Called by the native game thread. The selected path is read in place.
    public String selectedGameFolder() {
        return getSharedPreferences("mka_folder", MODE_PRIVATE).getString("path", "");
    }

    private void chooseGameFolder() {
        if (choosingFolder || isFinishing()) return;
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION |
                        Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        try {
            choosingFolder = true;
            startActivityForResult(intent, GAME_FOLDER_REQUEST);
        } catch (ActivityNotFoundException e) {
            choosingFolder = false;
            folderMessage("No folder picker is available on this phone.");
        }
    }

    // The native Xbox file layer needs a real local filesystem directory.
    // Only the standard local storage provider is supported, not cloud URIs.
    private File localFolder(Uri uri) throws java.io.IOException {
        if (!"com.android.externalstorage.documents".equals(uri.getAuthority()))
            throw new java.io.IOException("Choose a folder on the phone or a mounted SD card.");
        String id = android.provider.DocumentsContract.getTreeDocumentId(uri);
        int colon = id.indexOf(':');
        if (colon < 0) throw new java.io.IOException("Invalid folder ID.");
        String volume = id.substring(0, colon);
        String relative = id.substring(colon + 1);
        File base;
        if (volume.equalsIgnoreCase("primary")) {
            base = Environment.getExternalStorageDirectory();
        } else {
            if (!volume.matches("[A-Za-z0-9-]+"))
                throw new java.io.IOException("Unsupported storage volume.");
            base = new File("/storage", volume);
        }
        File root = base.getCanonicalFile();
        File chosen = new File(root, relative).getCanonicalFile();
        if (!chosen.getPath().startsWith(root.getPath() + File.separator))
            throw new java.io.IOException("Choose a game subfolder.");
        if (!chosen.isDirectory() || !chosen.canRead())
            throw new java.io.IOException("The folder cannot be read. Grant storage access first.");
        return chosen;
    }

    private void folderMessage(String message) {
        dialog = new AlertDialog.Builder(this)
                .setTitle("Game folder")
                .setMessage(message)
                .setPositiveButton("Choose folder", (d, w) -> chooseGameFolder())
                .setNegativeButton("Exit", (d, w) -> finish())
                .setCancelable(false).show();
    }

    private void askForGame() {
        if (choosingFolder || (dialog != null && dialog.isShowing())) return;
        String path = selectedGameFolder();
        if (!path.isEmpty() && hasGame(new File(path))) return;
        if (!hasStorageAccess()) {
            dialog = new AlertDialog.Builder(this)
                    .setTitle("Storage access")
                    .setMessage("Allow storage access so the game can read your chosen folder without copying files.")
                    .setPositiveButton("Allow", (d, w) -> openAccessSettings())
                    .setNegativeButton("Exit", (d, w) -> finish())
                    .setCancelable(false).show();
            return;
        }
        chooseGameFolder();
    }

""" + s[b:]
    a = s.index("    protected void onActivityResult(int requestCode, int resultCode, Intent data) {")
    b = s.index("    // the app's own page", a)
    s = s[:a] + """    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != GAME_FOLDER_REQUEST) return;
        choosingFolder = false;
        Uri uri = resultCode == RESULT_OK && data != null ? data.getData() : null;
        if (uri == null) { folderMessage("Select the folder containing default.xbe and the game data."); return; }
        try {
            File folder = localFolder(uri);
            if (!hasGame(folder)) throw new java.io.IOException("No default.xbe or Xbox disc image in this folder.");
            getSharedPreferences("mka_folder", MODE_PRIVATE).edit().putString("path", folder.getPath()).apply();
        } catch (Exception e) {
            folderMessage(e.getMessage() == null ? "Invalid folder." : e.getMessage());
        }
    }

""" + s[b:]
    # Android 10 can return from a runtime permission request without onResume.
    a = s.index("    private void openAccessSettings()")
    s = s[:a] + """    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(requestCode, permissions, results);
        if (requestCode == STORAGE_REQUEST) askForGame();
    }

""" + s[a:]
    # Remove old importer UI and unused importer instance.
    a = s.index("    private void askAllFilesAccess() {")
    b = s.index("    @Override\n    protected void onActivityResult", a)
    s = s[:a] + s[b:]
    s = re.sub(r"^.*private final GameImporter importer.*\n", "", s, flags=re.M)
    java.write_text(s, encoding="utf-8")

    cpp = root / "native/game_files.cpp"
    s = cpp.read_text(encoding="utf-8")
    a = s.index("std::vector<fs::path> AssetFolders() {")
    b = s.index("\nstd::string Sha1(", a)
    s = s[:a] + """std::vector<fs::path> AssetFolders() {
    auto* env = static_cast<JNIEnv*>(SDL_GetAndroidJNIEnv());
    auto activity = static_cast<jobject>(SDL_GetAndroidActivity());
    if (!env || !activity) return {};
    jclass cls = env->GetObjectClass(activity);
    jmethodID method = env->GetMethodID(cls, "selectedGameFolder", "()Ljava/lang/String;");
    jstring value = method ? static_cast<jstring>(env->CallObjectMethod(activity, method)) : nullptr;
    std::vector<fs::path> folders;
    if (env->ExceptionCheck()) { env->ExceptionClear(); value = nullptr; }
    if (value) {
        const char* path = env->GetStringUTFChars(value, nullptr);
        if (path && *path) folders.emplace_back(path);
        if (path) env->ReleaseStringUTFChars(value, path);
        env->DeleteLocalRef(value);
    }
    env->DeleteLocalRef(cls);
    env->DeleteLocalRef(activity);
    return folders;
}
""" + s[b:]
    # A different XBE is not compatible with the native code; never boot it.
    s = s.replace("if (!AskOtherRelease(other_name)) return -1;", "return -1; // wrong XBE revision")
    cpp.write_text(s, encoding="utf-8")
    # Build guard follows the SDK's generic implementation. Missing symbol is not invented.
    d3d = root / "src/d3d/d3d8.cpp"
    s = d3d.read_text(encoding="utf-8")
    s = s.replace("    SetDev(XDK_CDevice_VertexShader, SYM(D3D_FvfShader));",
                  "#if defined(HAS_D3D_FvfShader) && HAS_D3D_FvfShader\n"
                  "    SetDev(XDK_CDevice_VertexShader, SYM(D3D_FvfShader));\n#endif")
    d3d.write_text(s, encoding="utf-8")
    print("Direct folder access and D3D compatibility patch applied")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    patch(p.parse_args().root.resolve())
