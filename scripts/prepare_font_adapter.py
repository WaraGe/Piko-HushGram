from pathlib import Path
import json
piko = Path("piko/extensions/instagram/src/main/java/app/morphe/extension/instagram/patches/customise/font/CustomFont.java").read_text()
hush = Path("hushgram/extensions/instagram/src/main/java/app/hushgram/extension/instagram/misc/Fonts.java")
source = hush.read_text()
# Fail closed on partial application; repeated runs must not duplicate bytecode hooks.
font_patch_path = Path("hushgram/patches/src/main/kotlin/app/morphe/patches/instagram/misc/font/FontPatch.kt")
existing_patch = font_patch_path.read_text()
java_markers = ("pikoInterfaceFontName(", "pikoDescriptorTypeface(", "pikoApplyResolvedTypeface(")
kotlin_markers = ("hookPikoTypefaceRepository()", "hookPikoReactNativeFont()", "hookPikoComposeTypeface()")
java_present = [marker in source for marker in java_markers]
kotlin_present = [marker in existing_patch for marker in kotlin_markers]
if all(java_present) and all(kotlin_present):
    assert source.count("private static boolean pikoInterfaceFontName(") == 1
    assert source.count("public static Typeface pikoDescriptorTypeface(") == 1
    assert existing_patch.count("private fun BytecodePatchContext.hookPikoTypefaceRepository()") == 1
    assert existing_patch.count("private fun BytecodePatchContext.hookPikoReactNativeFont()") == 1
    assert existing_patch.count("private fun BytecodePatchContext.hookPikoComposeTypeface()") == 1
    assert existing_patch.count("        hookPikoTypefaceRepository()") == 1
    assert existing_patch.count("        hookPikoReactNativeFont()") == 1
    assert existing_patch.count("        hookPikoComposeTypeface()") == 1
    assert "invoke-static { v$descriptor, v$register }, $PIKO_DESCRIPTOR" in existing_patch
    assert existing_patch.count("invoke-static/range { v$register .. v$register }, $PIKO_RESOLVED") >= 2
    assert "Utils.settingsReady() && chosen() != null" in source
    assert "if (injected == 0) refuse(\"Piko Compose: zero Typeface constructor sites; Compose font coverage unverified\")" in existing_patch
    assert "if (injected == 0) refuse(" in existing_patch
    assert "return interfaceFont ? pikoApplyResolvedTypeface(original) : pikoKeepContentTypeface(original);" in source
    print("Font adapter already applied; no changes made")
    raise SystemExit(0)
assert not any(java_present) and not any(kotlin_present), "Partial font adapter detected; refusing duplicate injection"
assert "public final class Fonts" in source
assert "static Typeface styled(" in source
assert "private static final String[] INTERFACE_FONT_NAMES" in piko
# Piko distinguishes interface font descriptors from creative/content fonts.
# Bring that isolated classification into HushGram's own font runtime, rather
# than introducing Piko's incompatible preferences and patch registration.
begin = piko.index("private static final String[] INTERFACE_FONT_NAMES")
stop = piko.index("};", begin) + 2
names = piko[begin:stop].replace("private static final", "private static final", 1)
anchor = "public final class Fonts {"
assert source.count(anchor) == 1
source = source.replace(anchor, anchor + chr(10) + "    // Interface font families from Piko; used by the font adapter." + chr(10) + "    " + names + chr(10), 1)
# This helper is isolated and deliberately leaves content fonts untouched.
helper = """
    /** Piko's interface-versus-content font distinction. */
    private static boolean pikoInterfaceFontName(String name) {
        if (name == null) return false;
        String normalized = name.toUpperCase(java.util.Locale.ROOT);
        for (String prefix : INTERFACE_FONT_NAMES) {
            if (normalized.startsWith(prefix)) return true;
        }
        return false;
    }
"""
assert "normalized.startsWith(prefix)" in helper and "normalized.contains(prefix)" not in helper
source = source.replace(names + chr(10), names + chr(10) + helper, 1)

source = source.replace(helper, helper + """
    // Descriptor identity matters: the same Java class can represent both
    // interface and user-created story/reel font families.
    // Do not cache arbitrary descriptor.toString(): identity strings are unstable
    // and can grow without bound as Instagram creates new descriptor objects.
    // Piko-style isolation: content receives a distinct Typeface object so the
    // interface's shared font can still be replaced without altering story text.
    // Typeface objects can be produced for every feed/DM render. Use weak keys
    // so the adapter does not retain every original Typeface indefinitely.
    // All access is synchronized; WeakHashMap itself is not thread-safe.
    // Class-level classification is unsafe: one descriptor class may hold multiple font families.
    private static final java.util.Map<Typeface, Boolean> PIKO_CONTENT_FONTS =
            java.util.Collections.synchronizedMap(new java.util.WeakHashMap<Typeface, Boolean>());
    private static final java.util.Map<Typeface, java.lang.ref.WeakReference<Typeface>> PIKO_CONTENT_COPIES =
            java.util.Collections.synchronizedMap(new java.util.WeakHashMap<Typeface, java.lang.ref.WeakReference<Typeface>>());
    private static Typeface pikoKeepContentTypeface(Typeface original) {
        if (original == null) return null;
        synchronized (PIKO_CONTENT_COPIES) {
            if (PIKO_CONTENT_FONTS.containsKey(original)) return original;
            java.lang.ref.WeakReference<Typeface> existing = PIKO_CONTENT_COPIES.get(original);
            Typeface copy = existing == null ? null : existing.get();
            if (copy == null) {
                copy = Typeface.create(original, original.getWeight(), original.isItalic());
                PIKO_CONTENT_COPIES.put(original, new java.lang.ref.WeakReference<>(copy));
            }
            // Typeface.create may return the same cached instance. Never mark
            // the shared original as content-only: doing so suppresses feed/DM
            // interface replacement globally for that Typeface.
            if (copy == original) return original;
            PIKO_CONTENT_FONTS.put(copy, Boolean.TRUE);
            return copy;
        }
    }
    private static boolean pikoFontActive() {
        // Preserve content fonts when HushGram has no active font override.
        return Utils.settingsReady() && chosen() != null;
    }
    public static Typeface pikoApplyResolvedTypeface(Typeface original) {
        if (original == null || !pikoFontActive() || PIKO_CONTENT_FONTS.containsKey(original)) return original;
        return prismTypeface(original);
    }
    public static Typeface pikoDescriptorTypeface(Object descriptor, Typeface original) {
        if (descriptor == null || original == null || !pikoFontActive()) return original;
        try {
            // Do not infer font family from an arbitrary object's toString().
            // A descriptor can be an opaque Instagram object, and treating an
            // unknown descriptor as content poisons shared Typeface instances.
            String descriptorName = null;
            if (descriptor instanceof CharSequence) {
                descriptorName = descriptor.toString();
            } else {
                for (String getter : new String[]{"getFontFamily", "getFamilyName", "getFontName"}) {
                    try {
                        java.lang.reflect.Method m = descriptor.getClass().getMethod(getter);
                        if (m.getParameterTypes().length != 0 || m.getReturnType() != String.class) continue;
                        Object value = m.invoke(descriptor);
                        if (value instanceof String) {
                            descriptorName = (String) value;
                            break;
                        }
                    } catch (ReflectiveOperationException ignored) { }
                }
            }
            if (descriptorName == null || descriptorName.isEmpty()) return original;
            boolean interfaceFont = pikoInterfaceFontName(descriptorName);
            return interfaceFont ? pikoApplyResolvedTypeface(original) : pikoKeepContentTypeface(original);
        } catch (Throwable ignored) { return original; }
    }
""", 1)

# Port Piko's TypefaceRepository resolver hook into HushGram's existing
# font runtime. The repository feeds classic Instagram text (feed/comments).
# Preserve HushGram's picker and font-style preservation.
font_patch = Path("hushgram/patches/src/main/kotlin/app/morphe/patches/instagram/misc/font/FontPatch.kt")
kotlin = font_patch.read_text()
kotlin = kotlin.replace("internal const val PRISM_TYPEFACE =", 'internal const val PIKO_DESCRIPTOR = "$FONTS->pikoDescriptorTypeface(Ljava/lang/Object;Landroid/graphics/Typeface;)Landroid/graphics/Typeface;"' + chr(10) + "internal const val PRISM_TYPEFACE =", 1)
kotlin = kotlin.replace("        swapFonts()" + chr(10), "        swapFonts()" + chr(10) + "        hookPikoTypefaceRepository()" + chr(10) + "        hookPikoReactNativeFont()" + chr(10) + "        hookPikoComposeTypeface()" + chr(10), 1)
marker = "private fun refuse(why: String): Nothing"
hook = """
/** Piko's TypefaceRepository resolver path, adapted to HushGram's font runtime. */
private fun BytecodePatchContext.hookPikoTypefaceRepository() {
    val repositories = classesLoadingString("TypefaceRepository:load_typeface")
    var injected = 0
    for (repository in repositories) {
        for (method in repository.methods) {
            if (method.returnType != TYPEFACE || method.implementation == null) continue
            val returns = method.code().withIndex()
                .filter { (_, instruction) -> instruction.opcode == Opcode.RETURN_OBJECT }
                .map { (at, instruction) -> at to (instruction as OneRegisterInstruction).registerA }
            // Piko requires the requested descriptor, not merely the returned Typeface.
            // Without a descriptor we must leave this resolver untouched rather than
            // replacing user-created story/reel fonts.
            val descriptor = if (method.parameterTypes.isNotEmpty() &&
                method.parameterTypes[0].startsWith("L"))
                method.parameterRegisterNumber(0) else -1
            if (descriptor !in 0..15) continue
            val target = mutable(method)
            for ((at, register) in returns.sortedByDescending { it.first }) {
                // The descriptor and return value must occupy different registers.
                // An in-place resolver can overwrite its descriptor with the Typeface;
                // passing that Typeface as the descriptor silently misclassifies fonts.
                if (register !in 0..15 || register == descriptor) continue
                injected++
                target.addInstructionsAtControlFlowLabel(at, \"\"\"
                    invoke-static { v$descriptor, v$register }, $PIKO_DESCRIPTOR
                    move-result-object v$register
                \"\"\".trimIndent())
            }
        }
    }
    if (injected == 0) refuse("Piko TypefaceRepository: zero safe return sites; font port unverified")
    println("Piko TypefaceRepository hook sites: $injected")
}

"""
# Route React Native and Compose through the same content-safe resolver.
kotlin = kotlin.replace('internal const val PRISM_TYPEFACE =', 'internal const val PIKO_RESOLVED = "$FONTS->pikoApplyResolvedTypeface(Landroid/graphics/Typeface;)Landroid/graphics/Typeface;"' + chr(10) + 'internal const val PRISM_TYPEFACE =', 1)
# React Native resolves the Optimistic variable font outside the classic repository.
rn_hook = '''
/** Piko's React Native Optimistic font registration path. */
private fun BytecodePatchContext.hookPikoReactNativeFont() {
    val candidates = classesLoadingString("Optimistic VF App Lite ")
    var injected = 0
    for (candidate in candidates) {
        for (method in candidate.methods) {
            if (method.implementation == null) continue
            val instructions = method.code()
            val sites = instructions.withIndex().filter { (at, instruction) ->
                instruction.opcode == Opcode.MOVE_RESULT_OBJECT && at > 0 &&
                    (instructions[at - 1] as? ReferenceInstruction)?.reference.let { ref ->
                        (ref as? MethodReference)?.returnType == TYPEFACE
                    }
            }.map { (at, instruction) -> at to (instruction as OneRegisterInstruction).registerA }
            val target = mutable(method)
            for ((at, register) in sites.sortedByDescending { it.first }) {
                injected++
                target.addInstructionsAtControlFlowLabel(at + 1, """
                    invoke-static/range { v$register .. v$register }, $PIKO_RESOLVED
                    move-result-object v$register
                """.trimIndent())
            }
        }
    }
    if (injected == 0) refuse("Piko React Native: zero Typeface resolver sites; DM font coverage unverified")
    println("Piko React Native hook sites: $injected")
}

'''
kotlin = kotlin.replace(marker, rn_hook + marker, 1)
assert marker in kotlin and kotlin.count("        hookPikoTypefaceRepository()") == 1, "repository hook insertion failed"
assert kotlin.count("        hookPikoReactNativeFont()") == 1, "React Native hook insertion failed"
assert "private fun BytecodePatchContext.hookPikoReactNativeFont()" in kotlin, "React Native hook definition missing"
assert 'if (injected == 0) refuse("Piko React Native: zero Typeface resolver sites; DM font coverage unverified")' in kotlin

# Compose resolves fonts outside Instagram's classic typeface repository.
compose_hook = '''
/** Replace Compose's resolved Typeface before it is wrapped in its result object. */
private fun BytecodePatchContext.hookPikoComposeTypeface() {
    val candidates = classesLoadingString("null cannot be cast to non-null type androidx.compose.ui.text.platform.AndroidTypeface")
    var injected = 0
    for (candidate in candidates) {
        for (method in candidate.methods) {
            if (method.implementation == null) continue
            val sites = method.code().withIndex().mapNotNull { (at, instruction) ->
                val ref = (instruction as? ReferenceInstruction)?.reference as? MethodReference
                    ?: return@mapNotNull null
                if (instruction.opcode != Opcode.INVOKE_DIRECT || ref.name != "<init>" ||
                    ref.parameterTypes.firstOrNull()?.toString() != TYPEFACE) return@mapNotNull null
                val call = instruction as? FiveRegisterInstruction ?: return@mapNotNull null
                if (call.registerCount < 2) return@mapNotNull null
                at to call.registerD
            }
            val target = mutable(method)
            for ((at, register) in sites.sortedByDescending { it.first }) {
                // Compose does not guarantee that its first argument is a font descriptor.
                // Reuse the content-Typeface registry instead of misclassifying it.
                injected++
                target.addInstructionsAtControlFlowLabel(at, """
                    invoke-static/range { v$register .. v$register }, $PIKO_RESOLVED
                    move-result-object v$register
                """.trimIndent())
            }
        }
    }
    if (injected == 0) refuse("Piko Compose: zero Typeface constructor sites; Compose font coverage unverified")
    println("Piko Compose hook sites: $injected")
}

'''
kotlin = kotlin.replace(marker, compose_hook + marker, 1)
assert kotlin.count("        hookPikoComposeTypeface()") == 1
assert kotlin.count("private fun BytecodePatchContext.hookPikoComposeTypeface()") == 1
assert "Piko Compose: zero Typeface constructor sites; Compose font coverage unverified" in kotlin
assert "private fun BytecodePatchContext.hookPikoComposeTypeface()" in kotlin
# The new RN/Compose hooks use the content-aware adapter directly.
# Never globally replace PRISM_TYPEFACE: HushGram's pre-existing Prism
# call sites must retain their original behavior.
assert 'invoke-static/range { v$register .. v$register }, $PRISM_TYPEFACE' not in rn_hook
assert 'invoke-static/range { v$register .. v$register }, $PIKO_RESOLVED' in rn_hook
# Leave HushGram's original Prism hooks unchanged.
kotlin = kotlin.replace(marker, hook + marker, 1)
assert "private fun BytecodePatchContext.hookPikoTypefaceRepository()" in kotlin, "repository hook definition missing"
assert "invoke-static { v$descriptor, v$register }, $PIKO_DESCRIPTOR" in kotlin
assert "pikoApplyResolvedTypeface" in source and "pikoKeepContentTypeface" in source
assert "boolean interfaceFont = pikoInterfaceFontName(descriptorName);" in source
assert "Utils.settingsReady() && chosen() != null" in source
assert "original == null || !pikoFontActive()" in source
assert "PIKO_INTERFACE_DESCRIPTORS" not in source
assert "PIKO_DESCRIPTOR_KINDS" not in source
assert "descriptor instanceof CharSequence" in source
assert "if (descriptorName == null || descriptorName.isEmpty()) return original;" in source
assert "$PIKO_RESOLVED" in kotlin, "descriptor hook not connected"
assert "if (descriptor !in 0..15) continue" in kotlin, "unsafe descriptor register"
assert "register == descriptor" in kotlin, "descriptor/result register alias guard missing"
assert "if (copy == original) return original;" in source
assert "new java.util.WeakHashMap" in source and "java.lang.ref.WeakReference<Typeface>" in source
font_patch.write_text(kotlin)
hush.write_text(source)
print("Piko interface font classification isolated; HushGram settings and storage unchanged")
print("Static checks passed: repository, React Native and Compose hooks injected once; runtime patch coverage not verified")

assert "Compose does not guarantee" in kotlin
