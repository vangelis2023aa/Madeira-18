#!/usr/bin/env python3
"""F1 2020 Low Power Mode: keep real pipelines, and stop wasting compiles.

The two measured LPM races after the first archive build sat at 37 and 40 fps
with the GPU about 42% busy. Prefetching on every shader bind compiled 494-662
Metal pipelines that the game never drew (vertex/pixel mismatches). Those
failures were absent from the earlier 38 fps logs. The archive also lived in
Caches, swallowed open errors, dropped chunks Metal could not write, and saved
many 1-pipeline files.

The next two LPM races, with the archive warm and mismatched compiles gone,
sat at 40 fps with the FEX cache off and 33 fps with it on. The GPU was about
45% busy and 11 ms a frame, encode prep was 9.4 ms, a bound UAV rebuilt the
shader resource table on every draw, 25 compute passes stayed unmerged, and
the 2-way FEX L1 still missed about 6000 times a second.

The 3182baf races then sat at 40 fps with the cache on and 41 fps with it off.
Race frames still spent about 9.5 ms in encode prep and 5.6 ms in flush, kept
42 render passes, filled the 128K FEX L1, and rebuilt a pipeline description
on every draw even when that pipeline was already ready.

This patch keeps the Direct3D 11 archive, stores it in Documents, starts a
compile only when a draw or dispatch has the final state, dirties only the
slots that hold a mapped dynamic buffer, rebuilds UAV bindings only when they
change, merges adjacent compute passes, and gives the FEX L1 four ways.
It also skips identical Direct3D 11 binds, skips a prefetch when the pipeline
is already ready, takes a shared pipeline-cache lock on a hit, reorders
independent Metal passes, and raises the iOS FEX L1 ceiling to 256K entries.
Shader-table slots stay fully encoded so each pass still records its resources.

The 989b57c IPA did not raise the measured 40 fps. Encode replay is still
about 9.4 ms and flush about 5.6 ms, with 42 render passes. This follow-up
merges render passes that only differed by argument buffer, reuses a shader
or constant table when access() still records the same GPU addresses, starts
the iOS FEX L1 at 128K entries instead of growing from 8K, and skips a Metal
pipeline or buffer-offset bind when that encoder already has the same state.

MADEIRA_DXMT_PSO_ARCHIVE=0, MADEIRA_DXMT_PSO_PREFETCH=0,
MADEIRA_DXMT_MAP_DIRTY_BOUND=0, MADEIRA_DXMT_UAV_DIRTY=0,
MADEIRA_PASS_MERGE_COMPUTE=0, MADEIRA_DXMT_IDENTICAL_STATE=0,
MADEIRA_DXMT_PSO_PREFETCH_READY=0, MADEIRA_DXMT_PSO_SHARED_LOCK=0,
MADEIRA_DXMT_ARG_REUSE=0, MADEIRA_PASS_REORDER=0,
MADEIRA_FEX_L1_128K=1, MADEIRA_PASS_MERGE_ARGBUF=0,
MADEIRA_DXMT_TABLE_REUSE=0, MADEIRA_FEX_L1_START_MIN=1, or
MADEIRA_WMT_SKIP_REDUNDANT=0 restores the matching old path.
"""
from pathlib import Path
import sys

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()


def must(path: Path, old: str, new: str, marker: str) -> None:
    text = path.read_text()
    if marker in text:
        print(f"already patched {path.relative_to(ROOT)}")
        return
    if old not in text:
        sys.exit(f"patch anchor missing in {path}:\n{old[:240]}")
    path.write_text(text.replace(old, new, 1))
    print(f"patched {path.relative_to(ROOT)}")


unix = ROOT / "dxmt/src/winemetal/unix/winemetal_unix.c"
must(
    unix,
    "static int madeira_arch_name(const char *dir) {\n"
    "  int expect = 0;\n"
    "  if (!dir || !*dir || strlen(dir) >= sizeof madeira_arch_dir) return 0;\n"
    "  if (!atomic_compare_exchange_strong(&madeira_arch_named, &expect, 1))\n"
    "    return !strcmp(madeira_arch_dir, dir);   /* named already: the same directory is fine */\n"
    "  strcpy(madeira_arch_dir, dir);\n"
    "  mkdir(madeira_arch_dir, 0755);\n"
    "  atomic_store_explicit(&madeira_arch_named, 2, memory_order_release);\n"
    "  return 1;\n"
    "}\n",
    "static int madeira_arch_has_chunk(const char *dir) {\n"
    "  DIR *d = opendir(dir);\n"
    "  struct dirent *e;\n"
    "  if (!d) return 0;\n"
    "  while ((e = readdir(d))) {\n"
    "    unsigned k;\n"
    "    int used = 0;\n"
    "    if (sscanf(e->d_name, \"chunk-%u%n\", &k, &used) == 1 && used && !strcmp(e->d_name + used, \".metalar\")) {\n"
    "      closedir(d);\n"
    "      return 1;\n"
    "    }\n"
    "  }\n"
    "  closedir(d);\n"
    "  return 0;\n"
    "}\n"
    "\n"
    "static int madeira_arch_name(const char *dir) {\n"
    "  int expect = 0;\n"
    "  char resolved[1024];\n"
    "  if (!dir || !*dir) return 0;\n"
    "  /* d3d11-pso-archive: a relative name is resolved under Documents. The\n"
    "   * archive comment already says these files outlive a cache purge. The\n"
    "   * previous D3D11 path used Caches, and two LPM races lost chunk writes\n"
    "   * there. Old Caches chunks are copied once so a warm archive is kept. */\n"
    "  if (dir[0] != '/') {\n"
    "#if TARGET_OS_IPHONE\n"
    "    NSString *docs = NSSearchPathForDirectoriesInDomains(NSDocumentDirectory, NSUserDomainMask, YES).firstObject;\n"
    "    NSString *caches = NSSearchPathForDirectoriesInDomains(NSCachesDirectory, NSUserDomainMask, YES).firstObject;\n"
    "    if (!docs.length) return 0;\n"
    "    if (snprintf(resolved, sizeof resolved, \"%s/%s\", docs.fileSystemRepresentation, dir) >= (int)sizeof resolved)\n"
    "      return 0;\n"
    "    [[NSFileManager defaultManager] createDirectoryAtPath:[NSString stringWithUTF8String:resolved]\n"
    "                             withIntermediateDirectories:YES attributes:nil error:nil];\n"
    "    if (caches.length && !madeira_arch_has_chunk(resolved)) {\n"
    "      char old_dir[1024];\n"
    "      if (snprintf(old_dir, sizeof old_dir, \"%s/%s\", caches.fileSystemRepresentation, dir) < (int)sizeof old_dir &&\n"
    "          madeira_arch_has_chunk(old_dir)) {\n"
    "        NSString *src = [NSString stringWithUTF8String:old_dir];\n"
    "        NSString *dst = [NSString stringWithUTF8String:resolved];\n"
    "        for (NSString *name in [[NSFileManager defaultManager] contentsOfDirectoryAtPath:src error:nil]) {\n"
    "          if (![name hasPrefix:@\"chunk-\"] || ![name hasSuffix:@\".metalar\"]) continue;\n"
    "          [[NSFileManager defaultManager] copyItemAtPath:[src stringByAppendingPathComponent:name]\n"
    "                                                  toPath:[dst stringByAppendingPathComponent:name] error:nil];\n"
    "        }\n"
    "        fprintf(stderr, \"[pso-archive] copied Caches chunks into Documents (d3d11-pso-archive)\\n\");\n"
    "      }\n"
    "    }\n"
    "    dir = resolved;\n"
    "#else\n"
    "    return 0;\n"
    "#endif\n"
    "  }\n"
    "  if (strlen(dir) >= sizeof madeira_arch_dir) return 0;\n"
    "  if (!atomic_compare_exchange_strong(&madeira_arch_named, &expect, 1))\n"
    "    return !strcmp(madeira_arch_dir, dir);   /* named already: the same directory is fine */\n"
    "  strcpy(madeira_arch_dir, dir);\n"
    "#if TARGET_OS_IPHONE\n"
    "  [[NSFileManager defaultManager] createDirectoryAtPath:[NSString stringWithUTF8String:madeira_arch_dir]\n"
    "                           withIntermediateDirectories:YES attributes:nil error:nil];\n"
    "#else\n"
    "  mkdir(madeira_arch_dir, 0755);\n"
    "#endif\n"
    "  atomic_store_explicit(&madeira_arch_named, 2, memory_order_release);\n"
    "  fprintf(stderr, \"[pso-archive] directory %s (d3d11-pso-archive)\\n\", madeira_arch_dir);\n"
    "  return 1;\n"
    "}\n",
    marker="d3d11-pso-archive: a relative name",
)
must(
    unix,
    "static void madeira_arch_save_archive(id<MTLBinaryArchive> open, unsigned n) {\n"
    "  char tmp[1200], path[1200];\n"
    "  NSError *err = nil;\n"
    "  unsigned k;\n"
    "  id<MTLBinaryArchive> a;\n"
    "  struct stat st;\n"
    "  BOOL ok;\n"
    "  if (!open || !n) return;\n"
    "  k = madeira_arch_next++;\n"
    "  snprintf(tmp, sizeof tmp, \"%s/chunk-%u.tmp\", madeira_arch_dir, k);\n"
    "  snprintf(path, sizeof path, \"%s/chunk-%u.metalar\", madeira_arch_dir, k);\n"
    "  ok = [open serializeToURL:[NSURL fileURLWithPath:[NSString stringWithUTF8String:tmp]] error:&err];\n"
    "  if (!ok || err || rename(tmp, path)) {\n"
    "    unlink(tmp);\n"
    "    fprintf(stderr, \"[pso-archive] chunk %u NOT saved (%u pipelines): %s\\n\", k, n,\n"
    "            err ? [[err localizedDescription] UTF8String] : \"rename failed\");\n"
    "    return;\n"
    "  }\n",
    "static int madeira_arch_save_archive(id<MTLBinaryArchive> open, unsigned n) {\n"
    "  char tmp[1200], path[1200];\n"
    "  NSError *err = nil;\n"
    "  unsigned k;\n"
    "  id<MTLBinaryArchive> a;\n"
    "  struct stat st;\n"
    "  BOOL ok;\n"
    "  if (!open || !n) return 1;\n"
    "  k = madeira_arch_next++;\n"
    "  snprintf(tmp, sizeof tmp, \"%s/chunk-%u.tmp\", madeira_arch_dir, k);\n"
    "  snprintf(path, sizeof path, \"%s/chunk-%u.metalar\", madeira_arch_dir, k);\n"
    "#if TARGET_OS_IPHONE\n"
    "  [[NSFileManager defaultManager] createDirectoryAtPath:[NSString stringWithUTF8String:madeira_arch_dir]\n"
    "                           withIntermediateDirectories:YES attributes:nil error:nil];\n"
    "#endif\n"
    "  ok = [open serializeToURL:[NSURL fileURLWithPath:[NSString stringWithUTF8String:tmp]] error:&err];\n"
    "  if (!ok || err) {   /* d3d11-pso-archive-save: one retry; the LPM log lost two chunks to a Caches write */\n"
    "    unlink(tmp);\n"
    "    err = nil;\n"
    "    ok = [open serializeToURL:[NSURL fileURLWithPath:[NSString stringWithUTF8String:tmp]] error:&err];\n"
    "  }\n"
    "  if (!ok || err || rename(tmp, path)) {\n"
    "    unlink(tmp);\n"
    "    fprintf(stderr, \"[pso-archive] chunk %u NOT saved (%u pipelines): %s\\n\", k, n,\n"
    "            err ? [[err localizedDescription] UTF8String] : \"rename failed\");\n"
    "    return 0;\n"
    "  }\n",
    marker="d3d11-pso-archive-save: one retry",
)
must(
    unix,
    "    madeira_arch_say(what);\n"
    "  }\n"
    "}\n"
    "\n"
    "/* madeira_arch_q: the queue's open archive. */\n"
    "static void madeira_arch_save(void) {\n"
    "  unsigned n = madeira_arch_open_n;\n"
    "  madeira_arch_open_n = 0;\n"
    "  madeira_arch_save_archive(madeira_arch_open, n);\n"
    "  [madeira_arch_open release];\n"
    "  madeira_arch_open = nil;\n"
    "}\n",
    "    madeira_arch_say(what);\n"
    "  }\n"
    "  return 1;\n"
    "}\n"
    "\n"
    "/* madeira_arch_q: the queue's open archive. */\n"
    "static void madeira_arch_save(void) {\n"
    "  unsigned n = madeira_arch_open_n;\n"
    "  if (!madeira_arch_save_archive(madeira_arch_open, n)) return;   /* keep the pipelines and try again */\n"
    "  madeira_arch_open_n = 0;\n"
    "  [madeira_arch_open release];\n"
    "  madeira_arch_open = nil;\n"
    "}\n",
    marker="keep the pipelines and try again",
)
must(
    unix,
    "      if (s->n && now - s->last >= 9500000000ull) {\n"
    "        @autoreleasepool { madeira_arch_save_archive(s->open, s->n); }\n"
    "        [s->open release];\n"
    "        s->open = nil;\n"
    "        s->n = 0;\n"
    "      } else if (s->n) {\n"
    "        again = 1;\n"
    "      }\n",
    "      if (s->n && s->n < 32) {   /* d3d11-pso-archive-fill: a 10 s pause wrote 1-pipeline chunks */\n"
    "        again = 1;\n"
    "      } else if (s->n && now - s->last >= 9500000000ull) {\n"
    "        int saved = 0;\n"
    "        @autoreleasepool { saved = madeira_arch_save_archive(s->open, s->n); }\n"
    "        if (saved) {\n"
    "          [s->open release];\n"
    "          s->open = nil;\n"
    "          s->n = 0;\n"
    "        } else {\n"
    "          again = 1;\n"
    "        }\n"
    "      } else if (s->n) {\n"
    "        again = 1;\n"
    "      }\n",
    marker="d3d11-pso-archive-fill: a 10 s pause",
)
must(
    unix,
    "      if (s->n) {\n"
    "        @autoreleasepool { madeira_arch_save_archive(s->open, s->n); }\n"
    "        [s->open release];\n"
    "        s->open = nil;\n"
    "        s->n = 0;\n"
    "      }\n",
    "      if (s->n) {\n"
    "        int saved = 0;\n"
    "        @autoreleasepool { saved = madeira_arch_save_archive(s->open, s->n); }\n"
    "        if (saved) {   /* d3d11-pso-archive-flush-keep */\n"
    "          [s->open release];\n"
    "          s->open = nil;\n"
    "          s->n = 0;\n"
    "        }\n"
    "      }\n",
    marker="d3d11-pso-archive-flush-keep",
)
must(
    unix,
    "static void madeira_arch_save_handed(id<MTLBinaryArchive> open, unsigned n) {\n"
    "  dispatch_async(madeira_arch_q, ^{\n"
    "    @autoreleasepool { madeira_arch_save_archive(open, n); }\n"
    "    [open release];\n"
    "  });\n"
    "}\n",
    "static void madeira_arch_save_handed(id<MTLBinaryArchive> open, unsigned n) {\n"
    "  dispatch_async(madeira_arch_q, ^{\n"
    "    int saved = 0;\n"
    "    @autoreleasepool { saved = madeira_arch_save_archive(open, n); }   /* d3d11-pso-archive-hand */\n"
    "    if (saved) [open release];\n"
    "    else dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 2 * NSEC_PER_SEC), madeira_arch_q, ^{\n"
    "      madeira_arch_save_handed(open, n);\n"
    "    });\n"
    "  });\n"
    "}\n",
    marker="d3d11-pso-archive-hand",
)
must(
    unix,
    "    if (madeira_arch_open_n) {\n"
    "      if (now - madeira_arch_last_add >= 9500000000ull) madeira_arch_save();\n"
    "      else again = 1;\n"
    "    }\n",
    "    if (madeira_arch_open_n) {\n"
    "      if (madeira_arch_open_n >= 32 && now - madeira_arch_last_add >= 9500000000ull) madeira_arch_save();\n"
    "      else again = 1;   /* d3d11-pso-archive-fill-queue */\n"
    "    }\n",
    marker="d3d11-pso-archive-fill-queue",
)
must(
    unix,
    "        madeira_arch_open = [madeira_arch_device newBinaryArchiveWithDescriptor:desc error:&err];\n"
    "        [desc release];\n"
    "        err = nil;\n",
    "        madeira_arch_open = [madeira_arch_device newBinaryArchiveWithDescriptor:desc error:&err];\n"
    "        [desc release];\n"
    "        if (!madeira_arch_open)\n"
    "          fprintf(stderr, \"[pso-archive] queue archive open failed: %s\\n\",\n"
    "                  err ? [[err localizedDescription] UTF8String] : \"no error\");\n"
    "        err = nil;\n",
    marker="queue archive open failed",
)
must(
    unix,
    "  if (!s->open) {\n"
    "    MTLBinaryArchiveDescriptor *desc = [[MTLBinaryArchiveDescriptor alloc] init];\n"
    "    s->open = [device newBinaryArchiveWithDescriptor:desc error:&e];\n"
    "    [desc release];\n"
    "    e = nil;\n"
    "  }\n",
    "  if (!s->open) {\n"
    "    MTLBinaryArchiveDescriptor *desc = [[MTLBinaryArchiveDescriptor alloc] init];\n"
    "    s->open = [device newBinaryArchiveWithDescriptor:desc error:&e];\n"
    "    if (!s->open) {   /* d3d11-pso-archive-open: the LPM logs said \"no open archive\" and hid this error */\n"
    "      static unsigned open_fail;\n"
    "      if (open_fail++ < 4)\n"
    "        fprintf(stderr, \"[pso-archive] inline archive open failed: %s\\n\",\n"
    "                e ? [[e localizedDescription] UTF8String] : \"no error\");\n"
    "      e = nil;\n"
    "      s->open = [device newBinaryArchiveWithDescriptor:desc error:&e];\n"
    "    }\n"
    "    [desc release];\n"
    "    e = nil;\n"
    "  }\n",
    marker="d3d11-pso-archive-open: the LPM logs",
)
must(
    unix,
    "    if (madeira_arch && params->ret_pso && !err) madeira_arch_add(descriptor, 1);\n",
    "    if (madeira_arch && params->ret_pso) madeira_arch_add(descriptor, 1);   /* d3d11-pso-archive-add */\n",
    marker="d3d11-pso-archive-add",
)
must(
    unix,
    "    if (madeira_arch && params->ret_pso && !err) madeira_arch_add(descriptor, 0);\n",
    "    if (madeira_arch && params->ret_pso) madeira_arch_add(descriptor, 0);\n",
    marker="if (madeira_arch && params->ret_pso) madeira_arch_add(descriptor, 0);",
)
must(
    unix,
    "    if (madeira_arch && params->ret_pso && !err) madeira_arch_add(descriptor, 0);\n",
    "    if (madeira_arch && params->ret_pso) madeira_arch_add(descriptor, 0);   /* d3d11-pso-archive-add-vd */\n",
    marker="d3d11-pso-archive-add-vd",
)

cache = ROOT / "dxmt/src/d3d11/d3d11_pipeline_cache.cpp"
must(
    cache,
    '#include "util_env.hpp"\n',
    '#include "util_env.hpp"\n'
    '#include "winemetal.h"\n'
    "#include <mutex>\n",
    marker='#include "winemetal.h"',
)
must(
    cache,
    "  PipelineCache(MTLD3D11Device *pDevice) :\n"
    "      scache_(ShaderCache::getInstance(pDevice->GetDXMTDevice().metalVersion())),\n"
    "      device(pDevice),\n"
    "      blend_states(pDevice),\n"
    "      so_layouts(pDevice) {};\n",
    "  PipelineCache(MTLD3D11Device *pDevice) :\n"
    "      scache_(ShaderCache::getInstance(pDevice->GetDXMTDevice().metalVersion())),\n"
    "      device(pDevice),\n"
    "      blend_states(pDevice),\n"
    "      so_layouts(pDevice) {\n"
    "    /* d3d11-pso-archive: F1 2020 LPM logs recompiled scene pipelines for\n"
    "     * 200-550 ms because this archive was only named by the D3D12 runtime.\n"
    "     * Off: MADEIRA_DXMT_PSO_ARCHIVE=0. */\n"
    "    static std::once_flag archive_once;\n"
    "    std::call_once(archive_once, [] {\n"
    "      if (env::getEnvVar(\"MADEIRA_DXMT_PSO_ARCHIVE\") == \"0\") {\n"
    "        WARN(\"[pso-archive] d3d11 off (MADEIRA_DXMT_PSO_ARCHIVE=0)\");\n"
    "        return;\n"
    "      }\n"
    "      std::string dir = GetDXMTShaderCacheDirectory() + \"pso-archive\";\n"
    "      if (dir.size() >= 2 && dir[1] == ':')\n"
    "        dir = env::getUnixPath(dir);\n"
    "      if (dir.empty()) {\n"
    "        WARN(\"[pso-archive] d3d11 cache path has no unix name; Metal's cache only\");\n"
    "        return;\n"
    "      }\n"
    "      madeira_ctl_args args{};\n"
    "      args.op = 11;\n"
    "      args.ptr = (uint64_t)(uintptr_t)dir.c_str();\n"
    "      MadeiraCtl(&args);\n"
    "      WARN(\"[pso-archive] d3d11 \", args.ret ? \"keeping compiled pipelines in \" : \"could not name \", dir,\n"
    "           \" (off: MADEIRA_DXMT_PSO_ARCHIVE=0)\");\n"
    "    });\n"
    "  };\n",
    marker="d3d11-pso-archive: F1 2020 LPM logs",
)

ctx = ROOT / "dxmt/src/d3d11/d3d11_context_impl.cpp"
must(
    ctx,
    "  template <bool IndexedDraw>\n"
    "  void\n"
    "  InitializeGraphicsPipelineDesc(MTL_GRAPHICS_PIPELINE_DESC &Desc) {\n",
    "  /* d3d11-pso-draw-prefetch: start the Metal compile once the draw has its\n"
    "   * final shaders and targets. Binding one shader at a time made the old\n"
    "   * prefetch compile 494-662 mismatched pipelines in the F1 LPM logs.\n"
    "   * Off: MADEIRA_DXMT_PSO_PREFETCH=0. */\n"
    "  static bool\n"
    "  MadeiraPsoPrefetch() {\n"
    "    static const bool on = env::getEnvVar(\"MADEIRA_DXMT_PSO_PREFETCH\") != \"0\";\n"
    "    return on;\n"
    "  }\n"
    "\n"
    "  void\n"
    "  PrefetchRenderPipeline(bool indexed) {\n"
    "    if (!MadeiraPsoPrefetch())\n"
    "      return;\n"
    "    if (!state_.ShaderStages[PipelineStage::Vertex].Shader)\n"
    "      return;\n"
    "    if (state_.ShaderStages[PipelineStage::Hull].Shader || state_.ShaderStages[PipelineStage::Domain].Shader)\n"
    "      return;\n"
    "    auto GS = GetManagedShader<PipelineStage::Geometry>();\n"
    "    if (GS && GS->reflection().GeometryShader.GSPassThrough == ~0u)\n"
    "      return;\n"
    "    MTL_GRAPHICS_PIPELINE_DESC desc;\n"
    "    if (indexed)\n"
    "      InitializeGraphicsPipelineDesc<true>(desc);\n"
    "    else\n"
    "      InitializeGraphicsPipelineDesc<false>(desc);\n"
    "    if (!desc.VertexShader)\n"
    "      return;\n"
    "    MTLCompiledGraphicsPipeline *pipeline = nullptr;\n"
    "    device->CreateGraphicsPipeline(&desc, &pipeline);\n"
    "  }\n"
    "\n"
    "  void\n"
    "  PrefetchComputePipeline() {\n"
    "    if (!MadeiraPsoPrefetch())\n"
    "      return;\n"
    "    auto CS = GetManagedShader<PipelineStage::Compute>();\n"
    "    if (!CS)\n"
    "      return;\n"
    "    MTLCompiledComputePipeline *pipeline = nullptr;\n"
    "    MTL_COMPUTE_PIPELINE_DESC desc{CS};\n"
    "    device->CreateComputePipeline(&desc, &pipeline);\n"
    "  }\n"
    "\n"
    "  template <bool IndexedDraw>\n"
    "  void\n"
    "  InitializeGraphicsPipelineDesc(MTL_GRAPHICS_PIPELINE_DESC &Desc) {\n",
    marker="d3d11-pso-draw-prefetch: start the Metal compile",
)
must(
    ctx,
    "    if (status = FinalizeCurrentRenderPipeline<IndexedDraw>(); status == DrawCallStatus::Invalid) {\n"
    "      return status;\n"
    "    }\n",
    "    PrefetchRenderPipeline(IndexedDraw);   /* d3d11-pso-draw-prefetch */\n"
    "    if (status = FinalizeCurrentRenderPipeline<IndexedDraw>(); status == DrawCallStatus::Invalid) {\n"
    "      return status;\n"
    "    }\n",
    marker="PrefetchRenderPipeline(IndexedDraw);",
)
must(
    ctx,
    "  PreDispatch() {\n"
    "    if (!FinalizeCurrentComputePipeline()) {\n"
    "      return false;\n"
    "    }\n",
    "  PreDispatch() {\n"
    "    PrefetchComputePipeline();   /* d3d11-pso-draw-prefetch */\n"
    "    if (!FinalizeCurrentComputePipeline()) {\n"
    "      return false;\n"
    "    }\n",
    marker="PrefetchComputePipeline();   /* d3d11-pso-draw-prefetch */",
)

dirty_old = (
    "        if (bind_flag & D3D11_BIND_VERTEX_BUFFER) {\n"
    "          state_.InputAssembler.VertexBuffers.set_dirty();\n"
    "        }\n"
    "        if (bind_flag & D3D11_BIND_CONSTANT_BUFFER) {\n"
    "          for (auto &stage : state_.ShaderStages) {\n"
    "            stage.ConstantBuffers.set_dirty();\n"
    "          }\n"
    "        }\n"
    "        if (bind_flag & D3D11_BIND_SHADER_RESOURCE) {\n"
    "          for (auto &stage : state_.ShaderStages) {\n"
    "            stage.SRVs.set_dirty();\n"
    "          }\n"
    "        }\n"
)
dirty_new = (
    "        /* d3d11-map-dirty-bound: a DISCARD rename only changes buffers that\n"
    "         * are bound now. Dirtying every slot of every stage made F1 re-upload\n"
    "         * unchanged constants after each of millions of dynamic renames.\n"
    "         * Off: MADEIRA_DXMT_MAP_DIRTY_BOUND=0. */\n"
    "        static const bool dirty_bound = env::getEnvVar(\"MADEIRA_DXMT_MAP_DIRTY_BOUND\") != \"0\";\n"
    "        auto *mapped = GetResourceCommon(pResource);\n"
    "        if (!dirty_bound) {\n"
    "          if (bind_flag & D3D11_BIND_VERTEX_BUFFER)\n"
    "            state_.InputAssembler.VertexBuffers.set_dirty();\n"
    "          if (bind_flag & D3D11_BIND_CONSTANT_BUFFER) {\n"
    "            for (auto &stage : state_.ShaderStages)\n"
    "              stage.ConstantBuffers.set_dirty();\n"
    "          }\n"
    "          if (bind_flag & D3D11_BIND_SHADER_RESOURCE) {\n"
    "            for (auto &stage : state_.ShaderStages)\n"
    "              stage.SRVs.set_dirty();\n"
    "          }\n"
    "        } else {\n"
    "          if (bind_flag & D3D11_BIND_VERTEX_BUFFER) {\n"
    "            for (unsigned slot = 0; slot < 32; slot++) {\n"
    "              if (state_.InputAssembler.VertexBuffers.test_bound(slot) &&\n"
    "                  state_.InputAssembler.VertexBuffers.at(slot).Buffer.ptr() == mapped)\n"
    "                state_.InputAssembler.VertexBuffers.set_dirty(slot);\n"
    "            }\n"
    "          }\n"
    "          if (bind_flag & D3D11_BIND_CONSTANT_BUFFER) {\n"
    "            for (auto &stage : state_.ShaderStages) {\n"
    "              for (unsigned slot = 0; slot < 14; slot++) {\n"
    "                if (stage.ConstantBuffers.test_bound(slot) &&\n"
    "                    stage.ConstantBuffers.at(slot).Buffer.ptr() == mapped)\n"
    "                  stage.ConstantBuffers.set_dirty(slot);\n"
    "              }\n"
    "            }\n"
    "          }\n"
    "          if (bind_flag & D3D11_BIND_SHADER_RESOURCE) {\n"
    "            for (auto &stage : state_.ShaderStages) {\n"
    "              for (unsigned slot = 0; slot < 128; slot++) {\n"
    "                if (stage.SRVs.test_bound(slot) && stage.SRVs.at(slot).SRV &&\n"
    "                    stage.SRVs.at(slot).SRV->resource_.ptr() == mapped)\n"
    "                  stage.SRVs.set_dirty(slot);\n"
    "              }\n"
    "            }\n"
    "          }\n"
    "        }\n"
    "        /* d3d11-uav-dirty: a DISCARD rename changes the GPU address of a\n"
    "         * bound UAV. The draw path used to rebuild that table every time a\n"
    "         * UAV stayed bound, so the rename did not have to dirty the slot. */\n"
    "        if (bind_flag & D3D11_BIND_UNORDERED_ACCESS) {\n"
    "          for (unsigned slot = 0; slot < 64; slot++) {\n"
    "            if (state_.OutputMerger.UAVs.test_bound(slot) && state_.OutputMerger.UAVs.at(slot).View &&\n"
    "                state_.OutputMerger.UAVs.at(slot).View->resource_.ptr() == mapped)\n"
    "              state_.OutputMerger.UAVs.set_dirty(slot);\n"
    "            if (state_.ComputeStageUAV.UAVs.test_bound(slot) && state_.ComputeStageUAV.UAVs.at(slot).View &&\n"
    "                state_.ComputeStageUAV.UAVs.at(slot).View->resource_.ptr() == mapped)\n"
    "              state_.ComputeStageUAV.UAVs.set_dirty(slot);\n"
    "          }\n"
    "        }\n"
)

imm = ROOT / "dxmt/src/d3d11/d3d11_context_imm.cpp"
must(imm, dirty_old, dirty_new, marker="d3d11-map-dirty-bound: a DISCARD rename")
defn = ROOT / "dxmt/src/d3d11/d3d11_context_def.cpp"
must(defn, dirty_old, dirty_new, marker="d3d11-map-dirty-bound: a DISCARD rename")

tex_variants = (
    (
        "        for (auto &stage : state_.ShaderStages) {\n"
        "          stage.SRVs.set_dirty();\n"
        "        }\n",
        "        for (auto &stage : state_.ShaderStages) {\n"
        "          stage.SRVs.set_dirty();\n"
        "        }\n"
        "        /* d3d11-uav-dirty: a discarded dynamic texture can be bound as a UAV. */\n"
        "        state_.OutputMerger.UAVs.set_dirty();\n"
        "        state_.ComputeStageUAV.UAVs.set_dirty();\n",
    ),
    (
        "        for (auto &stage : state_.ShaderStages) {\n"
        "            stage.SRVs.set_dirty();\n"
        "        }\n",
        "        for (auto &stage : state_.ShaderStages) {\n"
        "            stage.SRVs.set_dirty();\n"
        "        }\n"
        "        /* d3d11-uav-dirty: a discarded dynamic texture can be bound as a UAV. */\n"
        "        state_.OutputMerger.UAVs.set_dirty();\n"
        "        state_.ComputeStageUAV.UAVs.set_dirty();\n",
    ),
)
for path in (imm, defn):
    text = path.read_text()
    if "d3d11-uav-dirty: a discarded dynamic texture" in text:
        print(f"already patched {path.relative_to(ROOT)}")
        continue
    count = 0
    for tex_old, tex_new in tex_variants:
        found = text.count(tex_old)
        if found:
            text = text.replace(tex_old, tex_new)
            count += found
    if count < 1:
        sys.exit(f"texture Map anchor missing in {path}")
    path.write_text(text)
    print(f"patched texture UAV dirty in {path.relative_to(ROOT)} ({count})")

must(
    ctx,
    "    bool dirty_srv = ShaderStage.SRVs.any_dirty_masked(reflection->SRVSlotMaskHi, reflection->SRVSlotMaskLo);\n"
    "    bool uav_bound = UAVBindingSet.any_bound_masked(reflection->UAVSlotMask);\n"
    "    if (!dirty_cbuffer && !dirty_sampler && !dirty_srv && !uav_bound)\n"
    "      return;\n",
    "    bool dirty_srv = ShaderStage.SRVs.any_dirty_masked(reflection->SRVSlotMaskHi, reflection->SRVSlotMaskLo);\n"
    "    /* d3d11-uav-dirty: a UAV that stayed bound used to rebuild the whole\n"
    "     * resource table on every draw. Rebuild it when the binding changes, and\n"
    "     * when a Map rename dirties the slot. Off: MADEIRA_DXMT_UAV_DIRTY=0. */\n"
    "    static const bool uav_dirty_only = env::getEnvVar(\"MADEIRA_DXMT_UAV_DIRTY\") != \"0\";\n"
    "    bool uav_bound = UAVBindingSet.any_bound_masked(reflection->UAVSlotMask);\n"
    "    bool dirty_uav = UAVBindingSet.any_dirty_masked(reflection->UAVSlotMask);\n"
    "    bool uav_needs_upload = uav_dirty_only ? dirty_uav : uav_bound;\n"
    "    if (!dirty_cbuffer && !dirty_sampler && !dirty_srv && !uav_needs_upload)\n"
    "      return;\n",
    marker="d3d11-uav-dirty: a UAV that stayed bound",
)
must(
    ctx,
    "    if (reflection->NumArguments && (dirty_sampler || dirty_srv || uav_bound)) {\n",
    "    if (reflection->NumArguments && (dirty_sampler || dirty_srv || uav_needs_upload)) {\n",
    marker="dirty_sampler || dirty_srv || uav_needs_upload",
)

dxmt_cpp = ROOT / "dxmt/src/dxmt/dxmt_context.cpp"
must(
    dxmt_cpp,
    "/* fix: aau-compute-pass-merge (rev=pass-merge-compute-1), see\n"
    " * madeiraMergeAdjacentCompute. Off unless MADEIRA_PASS_MERGE_COMPUTE=1 (any\n"
    " * value but 0); never in the 32-bit (i386) build. */\n"
    "bool\n"
    "MadeiraPassMergeComputeOn() {\n"
    "#if defined(__i386__)\n"
    "  return false;\n"
    "#else\n"
    "  static const bool on = [] {\n"
    "    const std::string value = env::getEnvVar(\"MADEIRA_PASS_MERGE_COMPUTE\");\n"
    "    const bool enabled = !value.empty() && value != \"0\";\n"
    "    if (enabled)\n"
    "      Logger::info(\"[pass-merge] rev=pass-merge-compute-1 on (MADEIRA_PASS_MERGE_COMPUTE=0 or unset turns it off)\");\n"
    "    return enabled;\n"
    "  }();\n"
    "  return on;\n"
    "#endif\n"
    "}\n",
    "/* fix: aau-compute-pass-merge (rev=pass-merge-compute-1), see\n"
    " * madeiraMergeAdjacentCompute. On unless MADEIRA_PASS_MERGE_COMPUTE=0.\n"
    " * The F1 LPM races left 25 compute passes a frame unmerged. Never in the\n"
    " * 32-bit (i386) build. d3d11-compute-merge-default. */\n"
    "bool\n"
    "MadeiraPassMergeComputeOn() {\n"
    "#if defined(__i386__)\n"
    "  return false;\n"
    "#else\n"
    "  static const bool on = [] {\n"
    "    const std::string value = env::getEnvVar(\"MADEIRA_PASS_MERGE_COMPUTE\");\n"
    "    const bool enabled = value != \"0\";\n"
    "    if (enabled)\n"
    "      Logger::info(\"[pass-merge] rev=pass-merge-compute-1 on (MADEIRA_PASS_MERGE_COMPUTE=0 turns it off)\");\n"
    "    return enabled;\n"
    "  }();\n"
    "  return on;\n"
    "#endif\n"
    "}\n",
    marker="d3d11-compute-merge-default",
)

lookup = ROOT / "FEX/FEXCore/Source/Interface/Core/LookupCache.h"
must(
    lookup,
    "#include <cstdint>\n"
    "#include <span>\n"
    "#include <stddef.h>\n"
    "#include <utility>\n"
    "#include <mutex>\n",
    "#include <cstdint>\n"
    "#include <span>\n"
    "#include <stddef.h>\n"
    "#include <utility>\n"
    "#include <mutex>\n"
    "#include <cstdlib>\n",
    marker="#include <mutex>\n#include <cstdlib>\n",
)
must(
    lookup,
    "#if defined(FEX_IOS_HOST)\n"
    "  constexpr static size_t L1_WAYS = 2;\n"
    "#else\n"
    "  constexpr static size_t L1_WAYS = 1;\n"
    "#endif\n",
    "#if defined(FEX_IOS_HOST)\n"
    "  /* fex-l1-4way: F1 LPM still took about 6000 C++ lookup misses a second\n"
    "   * with the 2-way cache full. Four ways keep the same 128K entries.\n"
    "   * MADEIRA_FEX_L1_WAYS=2 is not a runtime switch; this constant is the\n"
    "   * emitted probe. The previous 2-way cache stays the non-iOS shape. */\n"
    "  constexpr static size_t L1_WAYS = 4;\n"
    "#else\n"
    "  constexpr static size_t L1_WAYS = 1;\n"
    "#endif\n",
    marker="fex-l1-4way: F1 LPM still took",
)

# --- 3182baf follow-up: race still ~40 fps, encode prep ~9.5 ms, L1 full ---

must(
    ctx,
    "  IASetInputLayout(ID3D11InputLayout *pInputLayout) override {\n"
    "    std::lock_guard<mutex_t> lock(mutex);\n"
    "\n"
    "    if (auto expected = com_cast<IMTLD3D11InputLayout>(pInputLayout)) {\n"
    "      if (MadeiraStateSkip() && state_.InputAssembler.InputLayout.ptr() == expected.ptr())\n"
    "        return; /* [state-skip]: the layout the context has changes no pipeline */\n",
    "  IASetInputLayout(ID3D11InputLayout *pInputLayout) override {\n"
    "    std::lock_guard<mutex_t> lock(mutex);\n"
    "\n"
    "    /* d3d11-identical-state: F1 LPM still rebuilt the pipeline on every draw.\n"
    "     * Binding the layout the context already has changes nothing. The broader\n"
    "     * experimental state-skip stays off. Off: MADEIRA_DXMT_IDENTICAL_STATE=0. */\n"
    "    static const bool identical_state = env::getEnvVar(\"MADEIRA_DXMT_IDENTICAL_STATE\") != \"0\";\n"
    "    if (auto expected = com_cast<IMTLD3D11InputLayout>(pInputLayout)) {\n"
    "      if ((identical_state || MadeiraStateSkip()) && state_.InputAssembler.InputLayout.ptr() == expected.ptr())\n"
    "        return; /* [state-skip]: the layout the context has changes no pipeline */\n",
    marker="d3d11-identical-state: F1 LPM still rebuilt",
)
must(
    ctx,
    "      if (MadeiraStateSkip() && !state_.InputAssembler.InputLayout)\n"
    "        return; /* [state-skip] */\n"
    "      state_.InputAssembler.InputLayout = nullptr;\n",
    "      if ((identical_state || MadeiraStateSkip()) && !state_.InputAssembler.InputLayout)\n"
    "        return; /* [state-skip] */\n"
    "      state_.InputAssembler.InputLayout = nullptr;\n",
    marker="identical_state || MadeiraStateSkip()) && !state_.InputAssembler.InputLayout",
)
must(
    ctx,
    "    /* [state-skip]: the buffer, format and offset the context has are bound already */\n"
    "    if (pBuffer && MadeiraStateSkip() && state_.InputAssembler.IndexBuffer.ptr() == pBuffer &&\n"
    "        state_.InputAssembler.IndexBufferFormat == Format && state_.InputAssembler.IndexBufferOffset == Offset)\n"
    "      return;\n",
    "    /* [state-skip]: the buffer, format and offset the context has are bound already */\n"
    "    static const bool identical_state = env::getEnvVar(\"MADEIRA_DXMT_IDENTICAL_STATE\") != \"0\";\n"
    "    if (pBuffer && (identical_state || MadeiraStateSkip()) && state_.InputAssembler.IndexBuffer.ptr() == pBuffer &&\n"
    "        state_.InputAssembler.IndexBufferFormat == Format && state_.InputAssembler.IndexBufferOffset == Offset)\n"
    "      return;\n",
    marker="identical_state || MadeiraStateSkip()) && state_.InputAssembler.IndexBuffer.ptr()",
)
must(
    ctx,
    "    const bool same_factor =\n"
    "        MadeiraStateSkip() &&\n"
    "        !memcmp(state_.OutputMerger.BlendFactor, BlendFactor ? BlendFactor : kOnes, sizeof(float[4]));\n",
    "    static const bool identical_state = env::getEnvVar(\"MADEIRA_DXMT_IDENTICAL_STATE\") != \"0\";\n"
    "    const bool same_factor =\n"
    "        (identical_state || MadeiraStateSkip()) &&\n"
    "        !memcmp(state_.OutputMerger.BlendFactor, BlendFactor ? BlendFactor : kOnes, sizeof(float[4]));\n",
    marker="identical_state || MadeiraStateSkip()) &&\n        !memcmp(state_.OutputMerger.BlendFactor",
)
must(
    ctx,
    "    if (MadeiraStateSkip() && state_.OutputMerger.StencilRef == StencilRef &&\n"
    "        state_.OutputMerger.DepthStencilState == com_cast<IMTLD3D11DepthStencilState>(pDepthStencilState).ptr())\n"
    "      return;\n",
    "    static const bool identical_state = env::getEnvVar(\"MADEIRA_DXMT_IDENTICAL_STATE\") != \"0\";\n"
    "    if ((identical_state || MadeiraStateSkip()) && state_.OutputMerger.StencilRef == StencilRef &&\n"
    "        state_.OutputMerger.DepthStencilState == com_cast<IMTLD3D11DepthStencilState>(pDepthStencilState).ptr())\n"
    "      return;\n",
    marker="identical_state || MadeiraStateSkip()) && state_.OutputMerger.StencilRef",
)
must(
    ctx,
    "          if (!changed && MadeiraStateSkip())\n"
    "            continue; /* [state-skip]: bound already at this offset and stride */\n",
    "          static const bool identical_state = env::getEnvVar(\"MADEIRA_DXMT_IDENTICAL_STATE\") != \"0\";\n"
    "          if (!changed && (identical_state || MadeiraStateSkip()))\n"
    "            continue; /* [state-skip]: bound already at this offset and stride */\n",
    marker="!changed && (identical_state || MadeiraStateSkip())",
)

must(
    ctx,
    "  PrefetchRenderPipeline(bool indexed) {\n"
    "    if (!MadeiraPsoPrefetch())\n"
    "      return;\n"
    "    if (!state_.ShaderStages[PipelineStage::Vertex].Shader)\n"
    "      return;\n",
    "  PrefetchRenderPipeline(bool indexed) {\n"
    "    if (!MadeiraPsoPrefetch())\n"
    "      return;\n"
    "    /* d3d11-pso-prefetch-ready: a ready pipeline was compiled already. F1 LPM\n"
    "     * still rebuilt the description and took the cache lock on every draw.\n"
    "     * Off: MADEIRA_DXMT_PSO_PREFETCH_READY=0. */\n"
    "    static const bool skip_ready = env::getEnvVar(\"MADEIRA_DXMT_PSO_PREFETCH_READY\") != \"0\";\n"
    "    if (skip_ready && (cmdbuf_state == CommandBufferState::RenderPipelineReady ||\n"
    "                       cmdbuf_state == CommandBufferState::TessellationRenderPipelineReady ||\n"
    "                       cmdbuf_state == CommandBufferState::GeometryRenderPipelineReady))\n"
    "      return;\n"
    "    if (!state_.ShaderStages[PipelineStage::Vertex].Shader)\n"
    "      return;\n",
    marker="d3d11-pso-prefetch-ready: a ready pipeline",
)
must(
    ctx,
    "  PrefetchComputePipeline() {\n"
    "    if (!MadeiraPsoPrefetch())\n"
    "      return;\n"
    "    auto CS = GetManagedShader<PipelineStage::Compute>();\n",
    "  PrefetchComputePipeline() {\n"
    "    if (!MadeiraPsoPrefetch())\n"
    "      return;\n"
    "    static const bool skip_ready = env::getEnvVar(\"MADEIRA_DXMT_PSO_PREFETCH_READY\") != \"0\";\n"
    "    if (skip_ready && cmdbuf_state == CommandBufferState::ComputePipelineReady)\n"
    "      return;\n"
    "    auto CS = GetManagedShader<PipelineStage::Compute>();\n",
    marker="skip_ready && cmdbuf_state == CommandBufferState::ComputePipelineReady",
)

pso = ROOT / "dxmt/src/d3d11/d3d11_pipeline_cache.cpp"
must(
    pso,
    "  std::unordered_map<MTL_GRAPHICS_PIPELINE_DESC, std::unique_ptr<MTLCompiledGraphicsPipeline>> pipelines_;\n"
    "  dxmt::mutex mutex_;\n"
    "\n"
    "  std::unordered_map<MTL_GRAPHICS_PIPELINE_DESC, std::unique_ptr<MTLCompiledGeometryPipeline>> pipelines_gs_;\n"
    "  dxmt::mutex mutex_gs_;\n"
    "\n"
    "  std::unordered_map<MTL_GRAPHICS_PIPELINE_DESC, std::unique_ptr<MTLCompiledTessellationMeshPipeline>> pipelines_ts_;\n"
    "  dxmt::mutex mutex_ts_;\n"
    "\n"
    "  std::unordered_map<ManagedShader, std::unique_ptr<MTLCompiledComputePipeline>> pipelines_cs_;\n"
    "  dxmt::mutex mutex_cs_;\n",
    "  std::unordered_map<MTL_GRAPHICS_PIPELINE_DESC, std::unique_ptr<MTLCompiledGraphicsPipeline>> pipelines_;\n"
    "  /* d3d11-pso-shared-lock: F1 LPM looks up a warm pipeline on every draw.\n"
    "   * Hits take a shared lock, matching the shader cache. Off: MADEIRA_DXMT_PSO_SHARED_LOCK=0. */\n"
    "  std::shared_mutex mutex_;\n"
    "\n"
    "  std::unordered_map<MTL_GRAPHICS_PIPELINE_DESC, std::unique_ptr<MTLCompiledGeometryPipeline>> pipelines_gs_;\n"
    "  std::shared_mutex mutex_gs_;\n"
    "\n"
    "  std::unordered_map<MTL_GRAPHICS_PIPELINE_DESC, std::unique_ptr<MTLCompiledTessellationMeshPipeline>> pipelines_ts_;\n"
    "  std::shared_mutex mutex_ts_;\n"
    "\n"
    "  std::unordered_map<ManagedShader, std::unique_ptr<MTLCompiledComputePipeline>> pipelines_cs_;\n"
    "  std::shared_mutex mutex_cs_;\n",
    marker="d3d11-pso-shared-lock: F1 LPM looks up",
)
must(
    pso,
    "  void GetGraphicsPipeline(MTL_GRAPHICS_PIPELINE_DESC *pDesc,\n"
    "                           MTLCompiledGraphicsPipeline **ppPipeline) override {\n"
    "    std::lock_guard<dxmt::mutex> lock(mutex_);\n"
    "\n"
    "    if (auto iter = pipelines_.find(*pDesc); iter != pipelines_.end()) {\n"
    "      *ppPipeline = iter->second.get();\n"
    "      return;\n"
    "    }\n"
    "    auto [iter, inserted] = pipelines_.insert({*pDesc, CreateGraphicsPipeline(device, pDesc)});\n",
    "  void GetGraphicsPipeline(MTL_GRAPHICS_PIPELINE_DESC *pDesc,\n"
    "                           MTLCompiledGraphicsPipeline **ppPipeline) override {\n"
    "    static const bool shared_hits = env::getEnvVar(\"MADEIRA_DXMT_PSO_SHARED_LOCK\") != \"0\";\n"
    "    if (shared_hits) {\n"
    "      {\n"
    "        std::shared_lock<std::shared_mutex> lock(mutex_);\n"
    "        if (auto iter = pipelines_.find(*pDesc); iter != pipelines_.end()) {\n"
    "          *ppPipeline = iter->second.get();\n"
    "          return;\n"
    "        }\n"
    "      }\n"
    "      std::unique_lock<std::shared_mutex> lock(mutex_);\n"
    "      if (auto iter = pipelines_.find(*pDesc); iter != pipelines_.end()) {\n"
    "        *ppPipeline = iter->second.get();\n"
    "        return;\n"
    "      }\n"
    "      auto [iter, inserted] = pipelines_.insert({*pDesc, CreateGraphicsPipeline(device, pDesc)});\n"
    "      if (!inserted) {\n"
    "        D3D11_ASSERT(0 && \"duplicated graphics pipeline\");\n"
    "      } else {\n"
    "        scheduler_.submit(iter->second.get());\n"
    "      }\n"
    "      *ppPipeline = iter->second.get();\n"
    "      return;\n"
    "    }\n"
    "    std::unique_lock<std::shared_mutex> lock(mutex_);\n"
    "\n"
    "    if (auto iter = pipelines_.find(*pDesc); iter != pipelines_.end()) {\n"
    "      *ppPipeline = iter->second.get();\n"
    "      return;\n"
    "    }\n"
    "    auto [iter, inserted] = pipelines_.insert({*pDesc, CreateGraphicsPipeline(device, pDesc)});\n",
    marker="shared_hits) {\n      {\n        std::shared_lock<std::shared_mutex> lock(mutex_);",
)
must(
    pso,
    "    std::lock_guard<dxmt::mutex> lock(mutex_gs_);\n"
    "\n"
    "    if (auto iter = pipelines_gs_.find(*pDesc); iter != pipelines_gs_.end()) {\n",
    "    std::shared_lock<std::shared_mutex> shared(mutex_gs_, std::defer_lock);\n"
    "    std::unique_lock<std::shared_mutex> unique(mutex_gs_, std::defer_lock);\n"
    "    static const bool shared_hits = env::getEnvVar(\"MADEIRA_DXMT_PSO_SHARED_LOCK\") != \"0\";\n"
    "    if (shared_hits) {\n"
    "      shared.lock();\n"
    "      if (auto iter = pipelines_gs_.find(*pDesc); iter != pipelines_gs_.end()) {\n"
    "        *ppPipeline = iter->second.get();\n"
    "        return;\n"
    "      }\n"
    "      shared.unlock();\n"
    "    }\n"
    "    unique.lock();\n"
    "\n"
    "    if (auto iter = pipelines_gs_.find(*pDesc); iter != pipelines_gs_.end()) {\n",
    marker="std::shared_lock<std::shared_mutex> shared(mutex_gs_",
)
must(
    pso,
    "    std::lock_guard<dxmt::mutex> lock(mutex_ts_);\n"
    "\n"
    "    if (auto iter = pipelines_ts_.find(*pDesc); iter != pipelines_ts_.end()) {\n",
    "    std::shared_lock<std::shared_mutex> shared(mutex_ts_, std::defer_lock);\n"
    "    std::unique_lock<std::shared_mutex> unique(mutex_ts_, std::defer_lock);\n"
    "    static const bool shared_hits = env::getEnvVar(\"MADEIRA_DXMT_PSO_SHARED_LOCK\") != \"0\";\n"
    "    if (shared_hits) {\n"
    "      shared.lock();\n"
    "      if (auto iter = pipelines_ts_.find(*pDesc); iter != pipelines_ts_.end()) {\n"
    "        *ppPipeline = iter->second.get();\n"
    "        return;\n"
    "      }\n"
    "      shared.unlock();\n"
    "    }\n"
    "    unique.lock();\n"
    "\n"
    "    if (auto iter = pipelines_ts_.find(*pDesc); iter != pipelines_ts_.end()) {\n",
    marker="std::shared_lock<std::shared_mutex> shared(mutex_ts_",
)
must(
    pso,
    "   std::lock_guard<dxmt::mutex> lock(mutex_cs_);\n"
    "\n"
    "    if (auto iter = pipelines_cs_.find(pDesc->ComputeShader); iter != pipelines_cs_.end()) {\n",
    "    std::shared_lock<std::shared_mutex> shared(mutex_cs_, std::defer_lock);\n"
    "    std::unique_lock<std::shared_mutex> unique(mutex_cs_, std::defer_lock);\n"
    "    static const bool shared_hits = env::getEnvVar(\"MADEIRA_DXMT_PSO_SHARED_LOCK\") != \"0\";\n"
    "    if (shared_hits) {\n"
    "      shared.lock();\n"
    "      if (auto iter = pipelines_cs_.find(pDesc->ComputeShader); iter != pipelines_cs_.end()) {\n"
    "        *ppPipeline = iter->second.get();\n"
    "        return;\n"
    "      }\n"
    "      shared.unlock();\n"
    "    }\n"
    "    unique.lock();\n"
    "\n"
    "    if (auto iter = pipelines_cs_.find(pDesc->ComputeShader); iter != pipelines_cs_.end()) {\n",
    marker="std::shared_lock<std::shared_mutex> shared(mutex_cs_",
)

must(
    ctx,
    "      EmitST([=, arg = managed_shader->arguments_info()](ArgumentEncodingContext &enc) {\n"
    "        enc.encodeShaderResources<stage, kind>(reflection, arg, offset);\n"
    "      });\n"
    "      ShaderStage.Samplers.clear_dirty();\n"
    "      ShaderStage.SRVs.clear_dirty();\n",
    "      /* d3d11-arg-reuse: one dirty SRV rebuilt every shader-table slot. Copy\n"
    "       * the previous table and rewrite only the dirty slots. Off: MADEIRA_DXMT_ARG_REUSE=0. */\n"
    "      uint64_t srv_lo = 0, srv_hi = 0, samp = 0, uav = 0;\n"
    "      for (unsigned slot = 0; slot < 64; slot++) {\n"
    "        if (ShaderStage.SRVs.test_dirty(slot))\n"
    "          srv_lo |= 1ull << slot;\n"
    "        if (ShaderStage.SRVs.test_dirty(slot + 64))\n"
    "          srv_hi |= 1ull << slot;\n"
    "      }\n"
    "      for (unsigned slot = 0; slot < 16; slot++) {\n"
    "        if (ShaderStage.Samplers.test_dirty(slot))\n"
    "          samp |= 1ull << slot;\n"
    "      }\n"
    "      if (stage == PipelineStage::Pixel || stage == PipelineStage::Compute) {\n"
    "        for (unsigned slot = 0; slot < 64; slot++) {\n"
    "          if (UAVBindingSet.test_dirty(slot))\n"
    "            uav |= 1ull << slot;\n"
    "        }\n"
    "      }\n"
    "      EmitST([=, arg = managed_shader->arguments_info()](ArgumentEncodingContext &enc) {\n"
    "        enc.madeiraPrepareArgReuse(unsigned(stage), srv_lo, srv_hi, samp, uav);\n"
    "        enc.encodeShaderResources<stage, kind>(reflection, arg, offset);\n"
    "      });\n"
    "      ShaderStage.Samplers.clear_dirty();\n"
    "      ShaderStage.SRVs.clear_dirty();\n",
    marker="d3d11-arg-reuse: one dirty SRV rebuilt",
)

dxmt_hpp = ROOT / "dxmt/src/dxmt/dxmt_context.hpp"
must(
    dxmt_hpp,
    "  EncoderData encoder_head = {EncoderType::Null, nullptr, ~0ull};\n"
    "  EncoderData *encoder_last = &encoder_head;\n"
    "  EncoderData *encoder_current = nullptr;\n",
    "  EncoderData encoder_head = {EncoderType::Null, nullptr, ~0ull};\n"
    "  EncoderData *encoder_last = &encoder_head;\n"
    "  EncoderData *encoder_current = nullptr;\n"
    "  /* d3d11-arg-reuse: last shader table in this encoder, per stage. */\n"
    "  uint64_t madeira_arg_prev_off_[6] = {~0ull, ~0ull, ~0ull, ~0ull, ~0ull, ~0ull};\n"
    "  uint32_t madeira_arg_prev_qwords_[6] = {};\n"
    "  uint64_t madeira_arg_srv_lo_[6] = {};\n"
    "  uint64_t madeira_arg_srv_hi_[6] = {};\n"
    "  uint64_t madeira_arg_samp_[6] = {};\n"
    "  uint64_t madeira_arg_uav_[6] = {};\n"
    "  EncoderData *madeira_arg_prev_encoder_ = nullptr;\n"
    "public:\n"
    "  void madeiraPrepareArgReuse(unsigned stage, uint64_t srv_lo, uint64_t srv_hi, uint64_t samp, uint64_t uav) {\n"
    "    madeira_arg_srv_lo_[stage] = srv_lo;\n"
    "    madeira_arg_srv_hi_[stage] = srv_hi;\n"
    "    madeira_arg_samp_[stage] = samp;\n"
    "    madeira_arg_uav_[stage] = uav;\n"
    "  }\n"
    "  void madeiraResetArgReuse() {\n"
    "    for (unsigned i = 0; i < 6; i++) {\n"
    "      madeira_arg_prev_off_[i] = ~0ull;\n"
    "      madeira_arg_prev_qwords_[i] = 0;\n"
    "    }\n"
    "    madeira_arg_prev_encoder_ = nullptr;\n"
    "  }\n"
    "private:\n",
    marker="d3d11-arg-reuse: last shader table",
)

must(
    dxmt_cpp,
    "#include \"dxmt_context.hpp\"\n"
    "#if defined(__i386__)  /* madeira-bcd: 32-bit (i386) builds only, as the fork shipped it */\n"
    "#include <cstring>\n"
    "#endif\n",
    "#include \"dxmt_context.hpp\"\n"
    "#include <cstring>\n",
    marker="#include \"dxmt_context.hpp\"\n#include <cstring>\n",
)
must(
    dxmt_cpp,
    "  encoder_current = encoder_info;\n"
    "\n"
    "  currentFrameStatistics().render_pass_count++;\n",
    "  encoder_current = encoder_info;\n"
    "  madeiraResetArgReuse();\n"
    "\n"
    "  currentFrameStatistics().render_pass_count++;\n",
    marker="madeiraResetArgReuse();\n\n  currentFrameStatistics().render_pass_count++;",
)
must(
    dxmt_cpp,
    "  encoder_current = encoder_info;\n"
    "\n"
    "  currentFrameStatistics().compute_pass_count++;\n",
    "  encoder_current = encoder_info;\n"
    "  madeiraResetArgReuse();\n"
    "\n"
    "  currentFrameStatistics().compute_pass_count++;\n",
    marker="madeiraResetArgReuse();\n\n  currentFrameStatistics().compute_pass_count++;",
)
must(
    dxmt_cpp,
    "  auto BindingCount = reflection->NumArguments;\n"
    "  uint64_t *encoded_buffer = getMappedArgumentBuffer<uint64_t, stage == PipelineStage::Compute>(offset);\n"
    "\n"
    "  auto &UAVBindingSet = stage == PipelineStage::Compute ? cs_uav_ : om_uav_;\n"
    "\n"
    "  for (unsigned i = 0; i < BindingCount; i++) {\n"
    "    auto &arg = arguments[i];\n"
    "    switch (arg.Type) {\n"
    "    case SM50BindingType::ConstantBuffer: {\n"
    "      DXMT_UNREACHABLE\n"
    "    }\n"
    "    case SM50BindingType::Sampler: {\n",
    "  auto BindingCount = reflection->NumArguments;\n"
    "  uint64_t *encoded_buffer = getMappedArgumentBuffer<uint64_t, stage == PipelineStage::Compute>(offset);\n"
    "\n"
    "  auto &UAVBindingSet = stage == PipelineStage::Compute ? cs_uav_ : om_uav_;\n"
    "\n"
    "  /* d3d11-arg-reuse: keep unchanged slots from the previous table in this encoder.\n"
    "   * Every slot is encoded again. A copied table would skip\n"
    "   * access(), and this encoder still has to record the resource. A rename also\n"
    "   * changes the GPU address when Direct3D did not dirty the slot.\n"
    "   * MADEIRA_DXMT_ARG_REUSE is kept so an older launch line still starts. */\n"
    "  const unsigned stage_i = unsigned(stage);\n"
    "  (void)stage_i;\n"
    "\n"
    "  for (unsigned i = 0; i < BindingCount; i++) {\n"
    "    auto &arg = arguments[i];\n"
    "    switch (arg.Type) {\n"
    "    case SM50BindingType::ConstantBuffer: {\n"
    "      DXMT_UNREACHABLE\n"
    "    }\n"
    "    case SM50BindingType::Sampler: {\n",
    marker="d3d11-arg-reuse: keep unchanged slots",
)
must(
    dxmt_cpp,
    "    } else {\n"
    "      assert(0 && \"Not implemented or unreachable\");\n"
    "    }\n"
    "  }\n"
    "}\n"
    "\n"
    "CounterAllocation *\n"
    "ArgumentEncodingContext::getCounterAllocation(Rc<Counter> const &counter) {\n",
    "    } else {\n"
    "      assert(0 && \"Not implemented or unreachable\");\n"
    "    }\n"
    "  }\n"
    "  madeira_arg_prev_off_[stage_i] = offset;\n"
    "  madeira_arg_prev_qwords_[stage_i] = reflection->ArgumentTableQwords;\n"
    "  madeira_arg_prev_encoder_ = encoder_current;\n"
    "}\n"
    "\n"
    "CounterAllocation *\n"
    "ArgumentEncodingContext::getCounterAllocation(Rc<Counter> const &counter) {\n",
    marker="madeira_arg_prev_off_[stage_i] = offset;",
)

must(
    dxmt_cpp,
    "  /* pass-merge-compute-1: after the render/clear optimizer, so the list is in\n"
    "   * its final order; off unless MADEIRA_PASS_MERGE_COMPUTE=1. */\n"
    "  if (encoder_count > 1 && MadeiraPassMergeComputeOn())\n"
    "    madeiraMergeAdjacentCompute(encoders, encoder_count);\n",
    "  /* pass-merge-compute-1: after the render/clear optimizer, so the list is in\n"
    "   * its final order; off unless MADEIRA_PASS_MERGE_COMPUTE=1. */\n"
    "  if (encoder_count > 1 && MadeiraPassMergeComputeOn())\n"
    "    madeiraMergeAdjacentCompute(encoders, encoder_count);\n"
    "\n"
    "  /* d3d11-pass-reorder: the optimizer returned SWAP and never moved a pass.\n"
    "   * F1 LPM still flushed 42 render passes. Bubble a clear or render past a\n"
    "   * later independent encoder, then merge again. Off: MADEIRA_PASS_REORDER=0. */\n"
    "  static const bool pass_reorder = [] {\n"
    "    const bool on = env::getEnvVar(\"MADEIRA_PASS_REORDER\") != \"0\";\n"
    "    if (on)\n"
    "      Logger::info(\"[pass-merge] rev=pass-reorder-1 on (MADEIRA_PASS_REORDER=0 turns it off)\");\n"
    "    return on;\n"
    "  }();\n"
    "  if (encoder_count > 1 && pass_reorder) {\n"
    "    for (unsigned j = 0; j + 1 < encoder_count; j++) {\n"
    "      if (encoders[j]->type != EncoderType::Clear && encoders[j]->type != EncoderType::Render)\n"
    "        continue;\n"
    "      unsigned pos = j;\n"
    "      for (unsigned i = j + 1; i < encoder_count; i++) {\n"
    "        if (encoders[i]->type == EncoderType::Null)\n"
    "          continue;\n"
    "        if (checkEncoderRelation(encoders[pos], encoders[i]) == DXMT_ENCODER_LIST_OP_SYNCHRONIZE)\n"
    "          break;\n"
    "        if (encoders[pos]->type == EncoderType::Null)\n"
    "          break;\n"
    "        std::swap(encoders[pos], encoders[i]);\n"
    "        pos = i;\n"
    "      }\n"
    "    }\n"
    "    for (unsigned j = encoder_count - 2; j != ~0u; j--) {\n"
    "      if (encoders[j]->type != EncoderType::Clear && encoders[j]->type != EncoderType::Render)\n"
    "        continue;\n"
    "      for (unsigned i = j + 1; i < encoder_count; i++) {\n"
    "        if (encoders[i]->type == EncoderType::Null)\n"
    "          continue;\n"
    "        if (checkEncoderRelation(encoders[j], encoders[i]) == DXMT_ENCODER_LIST_OP_SYNCHRONIZE)\n"
    "          break;\n"
    "      }\n"
    "    }\n"
    "    if (MadeiraPassMergeComputeOn())\n"
    "      madeiraMergeAdjacentCompute(encoders, encoder_count);\n"
    "  }\n",
    marker="d3d11-pass-reorder: the optimizer returned SWAP",
)

must(
    lookup,
    "  constexpr static size_t MAX_L1_ENTRIES = 128 * 1024; // Must be a power of 2\n",
    "  /* fex-l1-256k: the 3182baf F1 LPM races filled the 128K cache on every\n"
    "   * hot thread. 256K entries are 4MB. MADEIRA_FEX_L1_128K=1 keeps 128K. */\n"
    "  constexpr static size_t MAX_L1_ENTRIES = 256 * 1024; // Must be a power of 2\n",
    marker="fex-l1-256k: the 3182baf F1 LPM races filled",
)
must(
    lookup,
    "        if (CurrentL1Entries < MAX_L1_ENTRIES) {\n",
    "        size_t madeira_l1_cap = MAX_L1_ENTRIES;\n"
    "#ifdef FEX_IOS_HOST\n"
    "        {\n"
    "          static const bool l1_128k = [] {\n"
    "            const char *e = std::getenv(\"MADEIRA_FEX_L1_128K\");\n"
    "            return e && e[0] == '1' && e[1] == '\\0';\n"
    "          }();\n"
    "          if (l1_128k)\n"
    "            madeira_l1_cap = 128 * 1024;\n"
    "        }\n"
    "#endif\n"
    "        if (CurrentL1Entries < madeira_l1_cap) {\n",
    marker="madeira_l1_cap = MAX_L1_ENTRIES",
)

# --- 989b57c follow-up: IPA did not raise FPS; encode replay ~9.4 ms, 42 render passes ---

must(
    dxmt_cpp,
    " * Off by default; MADEIRA_PASS_MERGE_ARGBUF=1 turns it on (any value but 0).\n"
    " * Never in the 32-bit (i386) build, whose commands can carry the argument\n"
    " * buffer's GPU address, and never for passes that use geometry,\n"
    " * tessellation or emulated stream output (they bind the argument buffer to\n"
    " * more stages and slots than the re-bind below covers). */\n"
    "bool\n"
    "ArgumentEncodingContext::madeiraPassMergeArgbufAllowed(RenderEncoderData *r0, RenderEncoderData *r1) {\n"
    "#if defined(__i386__)\n"
    "  (void)r0;\n"
    "  (void)r1;\n"
    "  return false;\n"
    "#else\n"
    "  static const bool enabled = [] {\n"
    "    const std::string value = env::getEnvVar(\"MADEIRA_PASS_MERGE_ARGBUF\");\n"
    "    const bool on = !value.empty() && value != \"0\";\n"
    "    if (on)\n"
    "      Logger::info(\"[pass-merge] rev=pass-merge-argbuf-1 on (MADEIRA_PASS_MERGE_ARGBUF=0 or unset turns it off)\");\n"
    "    return on;\n"
    "  }();\n",
    " * On unless MADEIRA_PASS_MERGE_ARGBUF=0. The 3182baf F1 LPM races kept 42\n"
    " * render passes; a later reorder can leave two matching passes with different\n"
    " * argument buffers. d3d11-argbuf-merge-default.\n"
    " * Never in the 32-bit (i386) build, whose commands can carry the argument\n"
    " * buffer's GPU address, and never for passes that use geometry,\n"
    " * tessellation or emulated stream output (they bind the argument buffer to\n"
    " * more stages and slots than the re-bind below covers). */\n"
    "bool\n"
    "ArgumentEncodingContext::madeiraPassMergeArgbufAllowed(RenderEncoderData *r0, RenderEncoderData *r1) {\n"
    "#if defined(__i386__)\n"
    "  (void)r0;\n"
    "  (void)r1;\n"
    "  return false;\n"
    "#else\n"
    "  static const bool enabled = [] {\n"
    "    const std::string value = env::getEnvVar(\"MADEIRA_PASS_MERGE_ARGBUF\");\n"
    "    const bool on = value != \"0\";\n"
    "    if (on)\n"
    "      Logger::info(\"[pass-merge] rev=pass-merge-argbuf-1 on (MADEIRA_PASS_MERGE_ARGBUF=0 turns it off)\");\n"
    "    return on;\n"
    "  }();\n",
    marker="d3d11-argbuf-merge-default",
)

must(
    dxmt_hpp,
    "  uint64_t madeira_arg_prev_off_[6] = {~0ull, ~0ull, ~0ull, ~0ull, ~0ull, ~0ull};\n"
    "  uint32_t madeira_arg_prev_qwords_[6] = {};\n"
    "  uint64_t madeira_arg_srv_lo_[6] = {};\n"
    "  uint64_t madeira_arg_srv_hi_[6] = {};\n"
    "  uint64_t madeira_arg_samp_[6] = {};\n"
    "  uint64_t madeira_arg_uav_[6] = {};\n"
    "  EncoderData *madeira_arg_prev_encoder_ = nullptr;\n",
    "  uint64_t madeira_arg_prev_off_[6] = {~0ull, ~0ull, ~0ull, ~0ull, ~0ull, ~0ull};\n"
    "  uint32_t madeira_arg_prev_qwords_[6] = {};\n"
    "  uint64_t madeira_arg_srv_lo_[6] = {};\n"
    "  uint64_t madeira_arg_srv_hi_[6] = {};\n"
    "  uint64_t madeira_arg_samp_[6] = {};\n"
    "  uint64_t madeira_arg_uav_[6] = {};\n"
    "  EncoderData *madeira_arg_prev_encoder_ = nullptr;\n"
    "  /* d3d11-table-reuse: last constant table and last bound offsets in this encoder. */\n"
    "  uint64_t madeira_cb_prev_off_[6] = {~0ull, ~0ull, ~0ull, ~0ull, ~0ull, ~0ull};\n"
    "  uint32_t madeira_cb_prev_qwords_[6] = {};\n"
    "  uint64_t madeira_bound_arg_off_[6] = {~0ull, ~0ull, ~0ull, ~0ull, ~0ull, ~0ull};\n"
    "  uint64_t madeira_bound_cb_off_[6] = {~0ull, ~0ull, ~0ull, ~0ull, ~0ull, ~0ull};\n",
    marker="d3d11-table-reuse: last constant table",
)
must(
    dxmt_hpp,
    "  void madeiraResetArgReuse() {\n"
    "    for (unsigned i = 0; i < 6; i++) {\n"
    "      madeira_arg_prev_off_[i] = ~0ull;\n"
    "      madeira_arg_prev_qwords_[i] = 0;\n"
    "    }\n"
    "    madeira_arg_prev_encoder_ = nullptr;\n"
    "  }\n",
    "  void madeiraResetArgReuse() {\n"
    "    for (unsigned i = 0; i < 6; i++) {\n"
    "      madeira_arg_prev_off_[i] = ~0ull;\n"
    "      madeira_arg_prev_qwords_[i] = 0;\n"
    "      madeira_cb_prev_off_[i] = ~0ull;\n"
    "      madeira_cb_prev_qwords_[i] = 0;\n"
    "      madeira_bound_arg_off_[i] = ~0ull;\n"
    "      madeira_bound_cb_off_[i] = ~0ull;\n"
    "    }\n"
    "    madeira_arg_prev_encoder_ = nullptr;\n"
    "  }\n"
    "  uint64_t madeiraReuseEncodedTable(unsigned stage, uint64_t offset, uint32_t qwords, bool compute, bool constant) {\n"
    "    /* d3d11-table-reuse: every slot already called access() and makeResident.\n"
    "     * If the new table matches the previous one in this encoder, bind that\n"
    "     * earlier table. A rename changes the GPU address, so the bytes differ\n"
    "     * and the new table stays. Off: MADEIRA_DXMT_TABLE_REUSE=0. */\n"
    "    static const bool on = env::getEnvVar(\"MADEIRA_DXMT_TABLE_REUSE\") != \"0\";\n"
    "    uint64_t *prev_off = constant ? madeira_cb_prev_off_ : madeira_arg_prev_off_;\n"
    "    uint32_t *prev_qwords = constant ? madeira_cb_prev_qwords_ : madeira_arg_prev_qwords_;\n"
    "    uint64_t bind = offset;\n"
    "    if (on && madeira_arg_prev_encoder_ == encoder_current && prev_off[stage] != ~0ull &&\n"
    "        prev_qwords[stage] == qwords && qwords) {\n"
    "      uint64_t *now = compute ? getMappedArgumentBuffer<uint64_t, true>(offset)\n"
    "                              : getMappedArgumentBuffer<uint64_t, false>(offset);\n"
    "      uint64_t *prev = compute ? getMappedArgumentBuffer<uint64_t, true>(prev_off[stage])\n"
    "                               : getMappedArgumentBuffer<uint64_t, false>(prev_off[stage]);\n"
    "      if (!std::memcmp(prev, now, size_t(qwords) * sizeof(uint64_t)))\n"
    "        bind = prev_off[stage];\n"
    "    }\n"
    "    prev_off[stage] = bind;\n"
    "    prev_qwords[stage] = qwords;\n"
    "    madeira_arg_prev_encoder_ = encoder_current;\n"
    "    return bind;\n"
    "  }\n",
    marker="d3d11-table-reuse: every slot already called access()",
)

must(
    dxmt_cpp,
    "  if constexpr (stage == PipelineStage::Compute) {\n"
    "    auto &cmd = encodeComputeCommand<wmtcmd_compute_setbufferoffset>();\n"
    "    cmd.type = WMTComputeCommandSetBufferOffset;\n"
    "    cmd.offset = getFinalArgumentBufferOffset<true>(offset);\n"
    "    cmd.index = SM50_BINDING_INDEX_CONSTANT_BUFFER;\n"
    "  } else {\n"
    "    auto &cmd = encodeRenderCommand<wmtcmd_render_setbufferoffset>();\n"
    "    cmd.offset = getFinalArgumentBufferOffset(offset);\n"
    "    cmd.index = SM50_BINDING_INDEX_CONSTANT_BUFFER;\n",
    "  uint64_t bind_offset = madeiraReuseEncodedTable(unsigned(stage), offset, reflection->NumConstantBuffers,\n"
    "                                                stage == PipelineStage::Compute, true);\n"
    "  if (madeira_bound_cb_off_[unsigned(stage)] == bind_offset)\n"
    "    return;\n"
    "  madeira_bound_cb_off_[unsigned(stage)] = bind_offset;\n"
    "  if constexpr (stage == PipelineStage::Compute) {\n"
    "    auto &cmd = encodeComputeCommand<wmtcmd_compute_setbufferoffset>();\n"
    "    cmd.type = WMTComputeCommandSetBufferOffset;\n"
    "    cmd.offset = getFinalArgumentBufferOffset<true>(bind_offset);\n"
    "    cmd.index = SM50_BINDING_INDEX_CONSTANT_BUFFER;\n"
    "  } else {\n"
    "    auto &cmd = encodeRenderCommand<wmtcmd_render_setbufferoffset>();\n"
    "    cmd.offset = getFinalArgumentBufferOffset(bind_offset);\n"
    "    cmd.index = SM50_BINDING_INDEX_CONSTANT_BUFFER;\n",
    marker="madeiraReuseEncodedTable(unsigned(stage), offset, reflection->NumConstantBuffers",
)

must(
    dxmt_cpp,
    "  if constexpr (stage == PipelineStage::Compute) {\n"
    "    auto &cmd = encodeComputeCommand<wmtcmd_compute_setbufferoffset>();\n"
    "    cmd.type = WMTComputeCommandSetBufferOffset;\n"
    "    cmd.offset = getFinalArgumentBufferOffset<true>(offset);\n"
    "    cmd.index = SM50_BINDING_INDEX_ARGUMENT_TABLE;\n"
    "  } else {\n"
    "    auto &cmd = encodeRenderCommand<wmtcmd_render_setbufferoffset>();\n"
    "    cmd.offset = getFinalArgumentBufferOffset(offset);\n"
    "    cmd.index = SM50_BINDING_INDEX_ARGUMENT_TABLE;\n",
    "  uint64_t bind_offset = madeiraReuseEncodedTable(unsigned(stage), offset, reflection->ArgumentTableQwords,\n"
    "                                                stage == PipelineStage::Compute, false);\n"
    "  if (madeira_bound_arg_off_[unsigned(stage)] == bind_offset) {\n"
    "    madeira_arg_prev_off_[stage_i] = bind_offset;\n"
    "    madeira_arg_prev_qwords_[stage_i] = reflection->ArgumentTableQwords;\n"
    "    madeira_arg_prev_encoder_ = encoder_current;\n"
    "    return;\n"
    "  }\n"
    "  madeira_bound_arg_off_[unsigned(stage)] = bind_offset;\n"
    "  if constexpr (stage == PipelineStage::Compute) {\n"
    "    auto &cmd = encodeComputeCommand<wmtcmd_compute_setbufferoffset>();\n"
    "    cmd.type = WMTComputeCommandSetBufferOffset;\n"
    "    cmd.offset = getFinalArgumentBufferOffset<true>(bind_offset);\n"
    "    cmd.index = SM50_BINDING_INDEX_ARGUMENT_TABLE;\n"
    "  } else {\n"
    "    auto &cmd = encodeRenderCommand<wmtcmd_render_setbufferoffset>();\n"
    "    cmd.offset = getFinalArgumentBufferOffset(bind_offset);\n"
    "    cmd.index = SM50_BINDING_INDEX_ARGUMENT_TABLE;\n",
    marker="madeiraReuseEncodedTable(unsigned(stage), offset, reflection->ArgumentTableQwords",
)
must(
    dxmt_cpp,
    "  madeira_arg_prev_off_[stage_i] = offset;\n"
    "  madeira_arg_prev_qwords_[stage_i] = reflection->ArgumentTableQwords;\n"
    "  madeira_arg_prev_encoder_ = encoder_current;\n"
    "}\n",
    "  madeira_arg_prev_off_[stage_i] = bind_offset;\n"
    "  madeira_arg_prev_qwords_[stage_i] = reflection->ArgumentTableQwords;\n"
    "  madeira_arg_prev_encoder_ = encoder_current;\n"
    "}\n",
    marker="madeira_arg_prev_off_[stage_i] = bind_offset;",
)

lookup_cpp = ROOT / "FEX/FEXCore/Source/Interface/Core/LookupCache.cpp"
must(
    lookup_cpp,
    "  if (DynamicL1Cache()) {\n"
    "    // Start at minimum size when dynamic.\n"
    "    L1PointerMask = MIN_L1_ENTRIES - 1;\n"
    "  } else {\n",
    "  if (DynamicL1Cache()) {\n"
    "    // Start at minimum size when dynamic.\n"
    "    L1PointerMask = MIN_L1_ENTRIES - 1;\n"
    "#ifdef FEX_IOS_HOST\n"
    "    /* fex-l1-start-128k: the 3182baf F1 LPM races filled the L1, and a\n"
    "     * dynamic cache starts at 8K and grows once a second. Start at 128K so\n"
    "     * the race does not spend those seconds in C++ lookup misses. The\n"
    "     * allocation is already the 256K ceiling. MADEIRA_FEX_L1_START_MIN=1\n"
    "     * keeps the 8K start. MADEIRA_FEX_L1_128K=1 still caps growth. */\n"
    "    {\n"
    "      const char *start_min = std::getenv(\"MADEIRA_FEX_L1_START_MIN\");\n"
    "      if (!(start_min && start_min[0] == '1' && start_min[1] == '\\0')) {\n"
    "        CurrentL1Entries = 128 * 1024;\n"
    "        L1PointerMask = CurrentL1Entries - 1;\n"
    "      }\n"
    "    }\n"
    "#endif\n"
    "  } else {\n",
    marker="fex-l1-start-128k: the 3182baf F1 LPM races filled",
)

imm_ctx = ROOT / "dxmt/src/d3d11/d3d11_context_imm.cpp"
must(
    imm_ctx,
    "    case D3D11_QUERY_OCCLUSION:\n"
    "    case D3D11_QUERY_OCCLUSION_PREDICATE: {\n"
    "      if (auto query = static_cast<MTLD3D11OcclusionQuery *>(pAsync)->Begin())\n"
    "        EmitST([query = Rc(query)](ArgumentEncodingContext &enc) mutable {\n"
    "          enc.beginVisibilityResultQuery(std::move(query));\n"
    "        });\n"
    "      break;\n"
    "    }\n",
    "    case D3D11_QUERY_OCCLUSION:\n"
    "    case D3D11_QUERY_OCCLUSION_PREDICATE: {\n"
    "      /* d3d11-skip-occlusion: Lab option. Off unless MADEIRA_DXMT_SKIP_OCCLUSION=1. */\n"
    "      static const bool skip_occlusion = env::getEnvVar(\"MADEIRA_DXMT_SKIP_OCCLUSION\") == \"1\";\n"
    "      if (skip_occlusion)\n"
    "        break;\n"
    "      if (auto query = static_cast<MTLD3D11OcclusionQuery *>(pAsync)->Begin())\n"
    "        EmitST([query = Rc(query)](ArgumentEncodingContext &enc) mutable {\n"
    "          enc.beginVisibilityResultQuery(std::move(query));\n"
    "        });\n"
    "      break;\n"
    "    }\n",
    marker="d3d11-skip-occlusion: Lab option",
)
must(
    imm_ctx,
    "    case D3D11_QUERY_OCCLUSION:\n"
    "    case D3D11_QUERY_OCCLUSION_PREDICATE: {\n"
    "      if (auto query = static_cast<MTLD3D11OcclusionQuery *>(pAsync)->End()) {\n",
    "    case D3D11_QUERY_OCCLUSION:\n"
    "    case D3D11_QUERY_OCCLUSION_PREDICATE: {\n"
    "      static const bool skip_occlusion = env::getEnvVar(\"MADEIRA_DXMT_SKIP_OCCLUSION\") == \"1\";\n"
    "      if (skip_occlusion)\n"
    "        break;\n"
    "      if (auto query = static_cast<MTLD3D11OcclusionQuery *>(pAsync)->End()) {\n",
    marker="skip_occlusion)\n        break;\n      if (auto query = static_cast<MTLD3D11OcclusionQuery *>(pAsync)->End())",
)
must(
    imm_ctx,
    "    case D3D11_QUERY_OCCLUSION: {\n"
    "      uint64_t null_data;\n"
    "      uint64_t *data_ptr = pData ? (uint64_t *)pData : &null_data;\n"
    "      hr = GetOcclusionData(static_cast<MTLD3D11OcclusionQuery *>(pAsync), data_ptr, GetDataFlags);\n"
    "      break;\n"
    "    }\n"
    "    case D3D11_QUERY_OCCLUSION_PREDICATE: {\n"
    "      BOOL null_data;\n"
    "      BOOL *data_ptr = pData ? (BOOL *)pData : &null_data;\n"
    "      hr = GetOcclusionData(static_cast<MTLD3D11OcclusionQuery *>(pAsync), data_ptr, GetDataFlags);\n"
    "      break;\n"
    "    }\n",
    "    case D3D11_QUERY_OCCLUSION: {\n"
    "      uint64_t null_data;\n"
    "      uint64_t *data_ptr = pData ? (uint64_t *)pData : &null_data;\n"
    "      static const bool skip_occlusion = env::getEnvVar(\"MADEIRA_DXMT_SKIP_OCCLUSION\") == \"1\";\n"
    "      if (skip_occlusion) {\n"
    "        *data_ptr = 1; /* report visible so a waiting game does not stall */\n"
    "        hr = S_OK;\n"
    "      } else {\n"
    "        hr = GetOcclusionData(static_cast<MTLD3D11OcclusionQuery *>(pAsync), data_ptr, GetDataFlags);\n"
    "      }\n"
    "      break;\n"
    "    }\n"
    "    case D3D11_QUERY_OCCLUSION_PREDICATE: {\n"
    "      BOOL null_data;\n"
    "      BOOL *data_ptr = pData ? (BOOL *)pData : &null_data;\n"
    "      static const bool skip_occlusion = env::getEnvVar(\"MADEIRA_DXMT_SKIP_OCCLUSION\") == \"1\";\n"
    "      if (skip_occlusion) {\n"
    "        *data_ptr = TRUE;\n"
    "        hr = S_OK;\n"
    "      } else {\n"
    "        hr = GetOcclusionData(static_cast<MTLD3D11OcclusionQuery *>(pAsync), data_ptr, GetDataFlags);\n"
    "      }\n"
    "      break;\n"
    "    }\n",
    marker="report visible so a waiting game does not stall",
)

defn_ctx = ROOT / "dxmt/src/d3d11/d3d11_context_def.cpp"
must(
    defn_ctx,
    "    case D3D11_QUERY_OCCLUSION:\n"
    "    case D3D11_QUERY_OCCLUSION_PREDICATE: {\n"
    "      auto building_query = ctx_state.building_visibility_queries.find(pAsync);\n",
    "    case D3D11_QUERY_OCCLUSION:\n"
    "    case D3D11_QUERY_OCCLUSION_PREDICATE: {\n"
    "      /* d3d11-skip-occlusion-deferred: Lab option. Off unless MADEIRA_DXMT_SKIP_OCCLUSION=1. */\n"
    "      static const bool skip_occlusion = env::getEnvVar(\"MADEIRA_DXMT_SKIP_OCCLUSION\") == \"1\";\n"
    "      if (skip_occlusion)\n"
    "        break;\n"
    "      auto building_query = ctx_state.building_visibility_queries.find(pAsync);\n",
    marker="d3d11-skip-occlusion-deferred: Lab option",
)
must(
    defn_ctx,
    "    case D3D11_QUERY_OCCLUSION:\n"
    "    case D3D11_QUERY_OCCLUSION_PREDICATE: {\n"
    "      auto building_query = ctx_state.building_visibility_queries.find(pAsync);\n"
    "      if (building_query == ctx_state.building_visibility_queries.end()) {\n",
    "    case D3D11_QUERY_OCCLUSION:\n"
    "    case D3D11_QUERY_OCCLUSION_PREDICATE: {\n"
    "      static const bool skip_occlusion = env::getEnvVar(\"MADEIRA_DXMT_SKIP_OCCLUSION\") == \"1\";\n"
    "      if (skip_occlusion)\n"
    "        break;\n"
    "      auto building_query = ctx_state.building_visibility_queries.find(pAsync);\n"
    "      if (building_query == ctx_state.building_visibility_queries.end()) {\n",
    marker="skip_occlusion)\n        break;\n      auto building_query = ctx_state.building_visibility_queries.find(pAsync);\n      if (building_query == ctx_state.building_visibility_queries.end())",
)

must(
    unix,
    "static int wmt_nil_pso_skip_on(void) {\n",
    "/* d3d11-flush-skip-same: F1 LPM flush is about 5.6 ms. A race rebinds the\n"
    " * same Metal pipeline and argument-buffer offsets many times. Skip the\n"
    " * Metal call when this encoder already has that state. Off:\n"
    " * MADEIRA_WMT_SKIP_REDUNDANT=0. */\n"
    "static int wmt_skip_redundant_on(void) {\n"
    "  static int on = -1;\n"
    "  if (on < 0) {\n"
    "    const char *e = getenv(\"MADEIRA_WMT_SKIP_REDUNDANT\");\n"
    "    on = !(e && e[0] == '0' && e[1] == '\\0');\n"
    "    if (on)\n"
    "      fprintf(stderr, \"[flush-skip] rev=d3d11-flush-skip-same on (MADEIRA_WMT_SKIP_REDUNDANT=0 turns it off)\\n\");\n"
    "  }\n"
    "  return on;\n"
    "}\n"
    "\n"
    "static int wmt_nil_pso_skip_on(void) {\n",
    marker="d3d11-flush-skip-same: F1 LPM flush is about 5.6 ms",
)
must(
    unix,
    "  id<MTLComputeCommandEncoder> encoder = (id<MTLComputeCommandEncoder>)params->encoder;\n"
    "  MTLSize threadgroup_size = {0, 0, 0};\n"
    "  BOOL nil_pso = NO; /* [nil-pso-skip] only ever YES with the switch on */\n",
    "  id<MTLComputeCommandEncoder> encoder = (id<MTLComputeCommandEncoder>)params->encoder;\n"
    "  MTLSize threadgroup_size = {0, 0, 0};\n"
    "  BOOL nil_pso = NO; /* [nil-pso-skip] only ever YES with the switch on */\n"
    "  const int skip_same = wmt_skip_redundant_on();\n"
    "  obj_handle_t last_pso = 0;\n"
    "  uint64_t last_off[32];\n"
    "  memset(last_off, 0xff, sizeof last_off);\n",
    marker="memset(last_off, 0xff, sizeof last_off);",
)
must(
    unix,
    "    case WMTComputeCommandSetPSO: {\n"
    "      struct wmtcmd_compute_setpso *body = (struct wmtcmd_compute_setpso *)next;\n"
    "      if (!body->pso) {\n"
    "        wmt_nil_pso_note(1);\n"
    "        if (wmt_nil_pso_skip_on()) {\n"
    "          nil_pso = YES;\n"
    "          break;\n"
    "        }\n"
    "      } else {\n"
    "        nil_pso = NO;\n"
    "      }\n"
    "      [encoder setComputePipelineState:(id<MTLComputePipelineState>)body->pso];\n"
    "      threadgroup_size.width = body->threadgroup_size.width;\n"
    "      threadgroup_size.height = body->threadgroup_size.height;\n"
    "      threadgroup_size.depth = body->threadgroup_size.depth;\n"
    "      break;\n"
    "    }\n"
    "    case WMTComputeCommandSetBuffer: {\n"
    "      struct wmtcmd_compute_setbuffer *body = (struct wmtcmd_compute_setbuffer *)next;\n"
    "      wmt_stale_check(body->buffer, \"compute setBuffer\");\n"
    "      [encoder setBuffer:(id<MTLBuffer>)body->buffer offset:body->offset atIndex:body->index];\n"
    "      break;\n"
    "    }\n"
    "    case WMTComputeCommandSetBufferOffset: {\n"
    "      struct wmtcmd_compute_setbufferoffset *body = (struct wmtcmd_compute_setbufferoffset *)next;\n"
    "      [encoder setBufferOffset:body->offset atIndex:body->index];\n"
    "      break;\n"
    "    }\n",
    "    case WMTComputeCommandSetPSO: {\n"


    "      struct wmtcmd_compute_setpso *body = (struct wmtcmd_compute_setpso *)next;\n"
    "      if (!body->pso) {\n"
    "        wmt_nil_pso_note(1);\n"
    "        if (wmt_nil_pso_skip_on()) {\n"
    "          nil_pso = YES;\n"
    "          break;\n"
    "        }\n"
    "      } else {\n"
    "        nil_pso = NO;\n"
    "      }\n"
    "      if (!(skip_same && body->pso && body->pso == last_pso &&\n"
    "            threadgroup_size.width == body->threadgroup_size.width &&\n"
    "            threadgroup_size.height == body->threadgroup_size.height &&\n"
    "            threadgroup_size.depth == body->threadgroup_size.depth))\n"
    "        [encoder setComputePipelineState:(id<MTLComputePipelineState>)body->pso];\n"
    "      last_pso = body->pso;\n"
    "      threadgroup_size.width = body->threadgroup_size.width;\n"
    "      threadgroup_size.height = body->threadgroup_size.height;\n"
    "      threadgroup_size.depth = body->threadgroup_size.depth;\n"
    "      break;\n"
    "    }\n"
    "    case WMTComputeCommandSetBuffer: {\n"
    "      struct wmtcmd_compute_setbuffer *body = (struct wmtcmd_compute_setbuffer *)next;\n"
    "      wmt_stale_check(body->buffer, \"compute setBuffer\");\n"
    "      [encoder setBuffer:(id<MTLBuffer>)body->buffer offset:body->offset atIndex:body->index];\n"
    "      if (body->index < 32)\n"
    "        last_off[body->index] = body->offset;\n"
    "      break;\n"
    "    }\n"
    "    case WMTComputeCommandSetBufferOffset: {\n"
    "      struct wmtcmd_compute_setbufferoffset *body = (struct wmtcmd_compute_setbufferoffset *)next;\n"
    "      if (skip_same && body->index < 32 && last_off[body->index] == body->offset)\n"
    "        break;\n"
    "      [encoder setBufferOffset:body->offset atIndex:body->index];\n"
    "      if (body->index < 32)\n"
    "        last_off[body->index] = body->offset;\n"
    "      break;\n"
    "    }\n",
    marker="if (skip_same && body->index < 32 && last_off[body->index] == body->offset)\n        break;\n      [encoder setBufferOffset:body->offset atIndex:body->index];",
)
must(
    unix,
    "    case WMTComputeCommandSetBytes: {\n"
    "      struct wmtcmd_compute_setbytes *body = (struct wmtcmd_compute_setbytes *)next;\n"
    "      wmt_census_sidecar_bytes(body->length);\n"
    "      [encoder setBytes:body->bytes.ptr length:body->length atIndex:body->index];\n"
    "      break;\n"
    "    }\n",
    "    case WMTComputeCommandSetBytes: {\n"
    "      struct wmtcmd_compute_setbytes *body = (struct wmtcmd_compute_setbytes *)next;\n"
    "      wmt_census_sidecar_bytes(body->length);\n"
    "      [encoder setBytes:body->bytes.ptr length:body->length atIndex:body->index];\n"
    "      if (body->index < 32)\n"
    "        last_off[body->index] = ~0ull;\n"
    "      break;\n"
    "    }\n",
    marker="last_off[body->index] = ~0ull;",
)
must(
    unix,
    "  id<MTLRenderCommandEncoder> encoder = (id<MTLRenderCommandEncoder>)params->encoder;\n"
    "  if (c11_active()) c11_commands(encoder, next);   /* dx11-capture */\n"
    "  BOOL nil_pso = NO; /* [nil-pso-skip] only ever YES with the switch on */\n",
    "  id<MTLRenderCommandEncoder> encoder = (id<MTLRenderCommandEncoder>)params->encoder;\n"
    "  if (c11_active()) c11_commands(encoder, next);   /* dx11-capture */\n"
    "  BOOL nil_pso = NO; /* [nil-pso-skip] only ever YES with the switch on */\n"
    "  const int skip_same = wmt_skip_redundant_on();\n"
    "  obj_handle_t last_pso = 0;\n"
    "  uint64_t last_voff[32], last_foff[32], last_moff[32], last_ooff[32];\n"
    "  memset(last_voff, 0xff, sizeof last_voff);\n"
    "  memset(last_foff, 0xff, sizeof last_foff);\n"
    "  memset(last_moff, 0xff, sizeof last_moff);\n"
    "  memset(last_ooff, 0xff, sizeof last_ooff);\n",
    marker="uint64_t last_voff[32], last_foff[32], last_moff[32], last_ooff[32];",
)
must(
    unix,
    "    case WMTRenderCommandSetVertexBuffer: {\n"
    "      struct wmtcmd_render_setbuffer *body = (struct wmtcmd_render_setbuffer *)next;\n"
    "      wmt_stale_check(body->buffer, \"render setVertexBuffer\");\n"
    "      [encoder setVertexBuffer:(id<MTLBuffer>)body->buffer offset:body->offset atIndex:body->index];\n"
    "      break;\n"
    "    }\n"
    "    case WMTRenderCommandSetVertexBufferOffset: {\n"
    "      struct wmtcmd_render_setbufferoffset *body = (struct wmtcmd_render_setbufferoffset *)next;\n"
    "      [encoder setVertexBufferOffset:body->offset atIndex:body->index];\n"
    "      break;\n"
    "    }\n"
    "    case WMTRenderCommandSetFragmentBuffer: {\n"
    "      struct wmtcmd_render_setbuffer *body = (struct wmtcmd_render_setbuffer *)next;\n"
    "      wmt_stale_check(body->buffer, \"render setFragmentBuffer\");\n"
    "      [encoder setFragmentBuffer:(id<MTLBuffer>)body->buffer offset:body->offset atIndex:body->index];\n"
    "      break;\n"
    "    }\n"
    "    case WMTRenderCommandSetFragmentBufferOffset: {\n"
    "      struct wmtcmd_render_setbufferoffset *body = (struct wmtcmd_render_setbufferoffset *)next;\n"
    "      [encoder setFragmentBufferOffset:body->offset atIndex:body->index];\n"
    "      break;\n"
    "    }\n"
    "    case WMTRenderCommandSetMeshBuffer: {\n"
    "      struct wmtcmd_render_setbuffer *body = (struct wmtcmd_render_setbuffer *)next;\n"
    "      wmt_stale_check(body->buffer, \"render setMeshBuffer\");\n"
    "      [encoder setMeshBuffer:(id<MTLBuffer>)body->buffer offset:body->offset atIndex:body->index];\n"
    "      break;\n"
    "    }\n"
    "    case WMTRenderCommandSetMeshBufferOffset: {\n"
    "      struct wmtcmd_render_setbufferoffset *body = (struct wmtcmd_render_setbufferoffset *)next;\n"
    "      [encoder setMeshBufferOffset:body->offset atIndex:body->index];\n"
    "      break;\n"
    "    }\n"
    "    case WMTRenderCommandSetObjectBuffer: {\n"
    "      struct wmtcmd_render_setbuffer *body = (struct wmtcmd_render_setbuffer *)next;\n"
    "      wmt_stale_check(body->buffer, \"render setObjectBuffer\");\n"
    "      [encoder setObjectBuffer:(id<MTLBuffer>)body->buffer offset:body->offset atIndex:body->index];\n"
    "      break;\n"
    "    }\n"
    "    case WMTRenderCommandSetObjectBufferOffset: {\n"
    "      struct wmtcmd_render_setbufferoffset *body = (struct wmtcmd_render_setbufferoffset *)next;\n"
    "      [encoder setObjectBufferOffset:body->offset atIndex:body->index];\n"
    "      break;\n"
    "    }\n",
    "    case WMTRenderCommandSetVertexBuffer: {\n"
    "      struct wmtcmd_render_setbuffer *body = (struct wmtcmd_render_setbuffer *)next;\n"
    "      wmt_stale_check(body->buffer, \"render setVertexBuffer\");\n"
    "      [encoder setVertexBuffer:(id<MTLBuffer>)body->buffer offset:body->offset atIndex:body->index];\n"
    "      if (body->index < 32)\n"
    "        last_voff[body->index] = body->offset;\n"
    "      break;\n"
    "    }\n"
    "    case WMTRenderCommandSetVertexBufferOffset: {\n"
    "      struct wmtcmd_render_setbufferoffset *body = (struct wmtcmd_render_setbufferoffset *)next;\n"
    "      if (skip_same && body->index < 32 && last_voff[body->index] == body->offset)\n"
    "        break;\n"
    "      [encoder setVertexBufferOffset:body->offset atIndex:body->index];\n"
    "      if (body->index < 32)\n"
    "        last_voff[body->index] = body->offset;\n"
    "      break;\n"
    "    }\n"
    "    case WMTRenderCommandSetFragmentBuffer: {\n"
    "      struct wmtcmd_render_setbuffer *body = (struct wmtcmd_render_setbuffer *)next;\n"
    "      wmt_stale_check(body->buffer, \"render setFragmentBuffer\");\n"
    "      [encoder setFragmentBuffer:(id<MTLBuffer>)body->buffer offset:body->offset atIndex:body->index];\n"
    "      if (body->index < 32)\n"
    "        last_foff[body->index] = body->offset;\n"
    "      break;\n"
    "    }\n"
    "    case WMTRenderCommandSetFragmentBufferOffset: {\n"
    "      struct wmtcmd_render_setbufferoffset *body = (struct wmtcmd_render_setbufferoffset *)next;\n"
    "      if (skip_same && body->index < 32 && last_foff[body->index] == body->offset)\n"
    "        break;\n"
    "      [encoder setFragmentBufferOffset:body->offset atIndex:body->index];\n"
    "      if (body->index < 32)\n"
    "        last_foff[body->index] = body->offset;\n"
    "      break;\n"
    "    }\n"
    "    case WMTRenderCommandSetMeshBuffer: {\n"
    "      struct wmtcmd_render_setbuffer *body = (struct wmtcmd_render_setbuffer *)next;\n"
    "      wmt_stale_check(body->buffer, \"render setMeshBuffer\");\n"
    "      [encoder setMeshBuffer:(id<MTLBuffer>)body->buffer offset:body->offset atIndex:body->index];\n"
    "      if (body->index < 32)\n"
    "        last_moff[body->index] = body->offset;\n"
    "      break;\n"
    "    }\n"
    "    case WMTRenderCommandSetMeshBufferOffset: {\n"
    "      struct wmtcmd_render_setbufferoffset *body = (struct wmtcmd_render_setbufferoffset *)next;\n"
    "      if (skip_same && body->index < 32 && last_moff[body->index] == body->offset)\n"
    "        break;\n"
    "      [encoder setMeshBufferOffset:body->offset atIndex:body->index];\n"
    "      if (body->index < 32)\n"
    "        last_moff[body->index] = body->offset;\n"
    "      break;\n"
    "    }\n"
    "    case WMTRenderCommandSetObjectBuffer: {\n"
    "      struct wmtcmd_render_setbuffer *body = (struct wmtcmd_render_setbuffer *)next;\n"
    "      wmt_stale_check(body->buffer, \"render setObjectBuffer\");\n"
    "      [encoder setObjectBuffer:(id<MTLBuffer>)body->buffer offset:body->offset atIndex:body->index];\n"
    "      if (body->index < 32)\n"
    "        last_ooff[body->index] = body->offset;\n"
    "      break;\n"
    "    }\n"
    "    case WMTRenderCommandSetObjectBufferOffset: {\n"
    "      struct wmtcmd_render_setbufferoffset *body = (struct wmtcmd_render_setbufferoffset *)next;\n"
    "      if (skip_same && body->index < 32 && last_ooff[body->index] == body->offset)\n"
    "        break;\n"
    "      [encoder setObjectBufferOffset:body->offset atIndex:body->index];\n"
    "      if (body->index < 32)\n"
    "        last_ooff[body->index] = body->offset;\n"
    "      break;\n"
    "    }\n",
    marker="if (skip_same && body->index < 32 && last_voff[body->index] == body->offset)",
)
must(
    unix,
    "    case WMTRenderCommandSetFragmentBytes: {\n"
    "      struct wmtcmd_render_setbytes *body = (struct wmtcmd_render_setbytes *)next;\n"
    "      wmt_census_sidecar_bytes(body->length);\n"
    "      [encoder setFragmentBytes:body->bytes.ptr length:body->length atIndex:body->index];\n"
    "      break;\n"
    "    }\n",
    "    case WMTRenderCommandSetFragmentBytes: {\n"
    "      struct wmtcmd_render_setbytes *body = (struct wmtcmd_render_setbytes *)next;\n"
    "      wmt_census_sidecar_bytes(body->length);\n"
    "      [encoder setFragmentBytes:body->bytes.ptr length:body->length atIndex:body->index];\n"
    "      if (body->index < 32)\n"
    "        last_foff[body->index] = ~0ull;\n"
    "      break;\n"
    "    }\n",
    marker="last_foff[body->index] = ~0ull;",
)
must(
    unix,
    "    case WMTRenderCommandSetPSO: {\n"
    "      struct wmtcmd_render_setpso *body = (struct wmtcmd_render_setpso *)next;\n"
    "      if (!body->pso) {\n"
    "        wmt_nil_pso_note(0);\n"
    "        if (wmt_nil_pso_skip_on() || wmt_async_pso_on()) {\n"
    "          nil_pso = YES;\n"
    "          break;\n"
    "        }\n"
    "      } else {\n"
    "        nil_pso = NO;\n"
    "      }\n"
    "      [encoder setRenderPipelineState:(id<MTLRenderPipelineState>)body->pso];\n"
    "      break;\n"
    "    }\n",
    "    case WMTRenderCommandSetPSO: {\n"
    "      struct wmtcmd_render_setpso *body = (struct wmtcmd_render_setpso *)next;\n"
    "      if (!body->pso) {\n"
    "        wmt_nil_pso_note(0);\n"
    "        if (wmt_nil_pso_skip_on() || wmt_async_pso_on()) {\n"
    "          nil_pso = YES;\n"
    "          break;\n"
    "        }\n"
    "      } else {\n"
    "        nil_pso = NO;\n"
    "      }\n"
    "      if (!(skip_same && body->pso && body->pso == last_pso))\n"
    "        [encoder setRenderPipelineState:(id<MTLRenderPipelineState>)body->pso];\n"
    "      last_pso = body->pso;\n"
    "      break;\n"
    "    }\n",
    marker="if (!(skip_same && body->pso && body->pso == last_pso))\n        [encoder setRenderPipelineState:",
)

print("F1 LPM performance patch applied")
