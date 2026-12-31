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

This patch keeps the Direct3D 11 archive, stores it in Documents, starts a
compile only when a draw or dispatch has the final state, dirties only the
slots that hold a mapped dynamic buffer, rebuilds UAV bindings only when they
change, merges adjacent compute passes, and gives the FEX L1 four ways.

MADEIRA_DXMT_PSO_ARCHIVE=0, MADEIRA_DXMT_PSO_PREFETCH=0,
MADEIRA_DXMT_MAP_DIRTY_BOUND=0, MADEIRA_DXMT_UAV_DIRTY=0,
MADEIRA_PASS_MERGE_COMPUTE=0, or MADEIRA_FEX_L1_WAYS=2 restores the matching
old path.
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

print("F1 LPM performance patch applied")
