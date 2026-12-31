#!/usr/bin/env python3
"""F1 2020 Low Power Mode: keep D3D11 pipelines, and start compiles before the draw.

Both measured LPM races sat at 38 fps with the GPU only ~42% busy. Scene
pipeline compiles stalled frames for 200-550 ms, and a compute compile stalled
one frame for 1303 ms. The existing Metal pipeline archive was never named for
Direct3D 11, so those compiles repeated. This patch names that archive for
D3D11 and starts the compile when the game binds the pipeline state.

MADEIRA_DXMT_PSO_ARCHIVE=0 or MADEIRA_DXMT_PSO_PREFETCH=0 restores the old path.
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
    "static int madeira_arch_name(const char *dir) {\n"
    "  int expect = 0;\n"
    "  char resolved[1024];\n"
    "  if (!dir || !*dir) return 0;\n"
    "  /* d3d11-pso-archive: a relative name is resolved under the app cache, the\n"
    "   * same place DXMT keeps its shader cache when DXMT_IOS_CACHE_DIR is on. */\n"
    "  if (dir[0] != '/') {\n"
    "#if TARGET_OS_IPHONE\n"
    "    NSString *base = NSSearchPathForDirectoriesInDomains(NSCachesDirectory, NSUserDomainMask, YES).firstObject;\n"
    "    if (!base.length) return 0;\n"
    "    if (snprintf(resolved, sizeof resolved, \"%s/%s\", base.fileSystemRepresentation, dir) >= (int)sizeof resolved)\n"
    "      return 0;\n"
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
    "  InvalidateRenderPipeline() {\n"
    "    if (cmdbuf_state != CommandBufferState::RenderPipelineReady &&\n"
    "        cmdbuf_state != CommandBufferState::TessellationRenderPipelineReady&&\n"
    "        cmdbuf_state != CommandBufferState::GeometryRenderPipelineReady)\n"
    "      return;\n"
    "    previous_render_pipeline_state = cmdbuf_state;\n"
    "    cmdbuf_state = CommandBufferState::RenderEncoderActive;\n"
    "  }\n",
    "  InvalidateRenderPipeline() {\n"
    "    if (cmdbuf_state == CommandBufferState::RenderPipelineReady ||\n"
    "        cmdbuf_state == CommandBufferState::TessellationRenderPipelineReady ||\n"
    "        cmdbuf_state == CommandBufferState::GeometryRenderPipelineReady) {\n"
    "      previous_render_pipeline_state = cmdbuf_state;\n"
    "      cmdbuf_state = CommandBufferState::RenderEncoderActive;\n"
    "    }\n"
    "    PrefetchRenderPipeline();\n"
    "  }\n",
    marker="PrefetchRenderPipeline();",
)
must(
    ctx,
    "  InvalidateComputePipeline() {\n"
    "    if (cmdbuf_state != CommandBufferState::ComputePipelineReady)\n"
    "      return;\n"
    "    cmdbuf_state = CommandBufferState::ComputeEncoderActive;\n"
    "  }\n",
    "  InvalidateComputePipeline() {\n"
    "    if (cmdbuf_state == CommandBufferState::ComputePipelineReady)\n"
    "      cmdbuf_state = CommandBufferState::ComputeEncoderActive;\n"
    "    PrefetchComputePipeline();\n"
    "  }\n",
    marker="PrefetchComputePipeline();",
)
must(
    ctx,
    "    if (should_invalidate_pass) {\n"
    "      InvalidateCurrentPass();\n"
    "    }\n"
    "  }\n",
    "    if (should_invalidate_pass) {\n"
    "      InvalidateCurrentPass();\n"
    "      PrefetchRenderPipeline();   /* d3d11-pso-prefetch: RT formats are part of the pipeline key */\n"
    "    }\n"
    "  }\n",
    marker="d3d11-pso-prefetch: RT formats",
)
must(
    ctx,
    "  template <bool IndexedDraw>\n"
    "  void\n"
    "  InitializeGraphicsPipelineDesc(MTL_GRAPHICS_PIPELINE_DESC &Desc) {\n",
    "  /* d3d11-pso-prefetch: start the Metal compile when the game binds the\n"
    "   * shaders or targets, so the draw is less likely to wait. The draw still\n"
    "   * waits if the pipeline is not ready. Off: MADEIRA_DXMT_PSO_PREFETCH=0. */\n"
    "  static bool\n"
    "  MadeiraPsoPrefetch() {\n"
    "    static const bool on = env::getEnvVar(\"MADEIRA_DXMT_PSO_PREFETCH\") != \"0\";\n"
    "    return on;\n"
    "  }\n"
    "\n"
    "  void\n"
    "  PrefetchRenderPipeline() {\n"
    "    if (!MadeiraPsoPrefetch())\n"
    "      return;\n"
    "    if (!state_.ShaderStages[PipelineStage::Vertex].Shader)\n"
    "      return;\n"
    "    if (state_.ShaderStages[PipelineStage::Hull].Shader || state_.ShaderStages[PipelineStage::Domain].Shader)\n"
    "      return;\n"
    "    auto GS = GetManagedShader<PipelineStage::Geometry>();\n"
    "    if (GS && GS->reflection().GeometryShader.GSPassThrough == ~0u)\n"
    "      return;\n"
    "    auto kick = [&](bool indexed) {\n"
    "      MTL_GRAPHICS_PIPELINE_DESC desc;\n"
    "      if (indexed)\n"
    "        InitializeGraphicsPipelineDesc<true>(desc);\n"
    "      else\n"
    "        InitializeGraphicsPipelineDesc<false>(desc);\n"
    "      if (!desc.VertexShader)\n"
    "        return;\n"
    "      MTLCompiledGraphicsPipeline *pipeline = nullptr;\n"
    "      device->CreateGraphicsPipeline(&desc, &pipeline);\n"
    "    };\n"
    "    kick(false);\n"
    "    if (state_.InputAssembler.IndexBuffer)\n"
    "      kick(true);\n"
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
    marker="d3d11-pso-prefetch: start the Metal compile",
)

print("F1 LPM performance patch applied")
