"""Windows x64, standard library only. No microphone or network access."""
import ctypes as c
import json
import math
import platform
import shutil
import statistics
import subprocess
import sys
import time
import winreg
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SIZE = 32 * 1024**2
clock = time.perf_counter_ns


def measure(run):
    def timed():
        start = clock()
        run()
        return (clock() - start) / 1e6
    cold = timed()
    warm = sum(timed() for _ in range(10))
    samples = [timed() for _ in range(100)]
    median = statistics.median(samples)
    return dict(first_ms=cold, warmup_ms=warm, median_ms=median,
                p95_ms=sorted(samples)[math.ceil(.95 * len(samples)) - 1],
                effective_GB_s=SIZE / median / 1e6, samples_ms=samples)


def check(result):
    if result:
        raise RuntimeError(f"CUDA driver returned {result}")


def gpu():
    start = clock()
    lib = c.WinDLL("nvcuda.dll")
    check(lib.cuInit(0))
    device = c.c_int()
    check(lib.cuDeviceGet(c.byref(device), 0))
    ctx = c.c_void_p()
    check(lib.cuCtxCreate_v2(c.byref(ctx), 0, device))
    try:
        setup = (clock() - start) / 1e6
        ptr = c.c_uint64()
        check(lib.cuMemAlloc_v2(c.byref(ptr), c.c_size_t(SIZE)))

        def fill():
            check(lib.cuMemsetD8_v2(ptr, 91, c.c_size_t(SIZE)))
            check(lib.cuCtxSynchronize())

        result = measure(fill)
        host = c.create_string_buffer(SIZE)
        check(lib.cuMemcpyDtoH_v2(host, ptr, c.c_size_t(SIZE)))
        if host.raw != b"[" * SIZE:
            raise RuntimeError("GPU fill mismatch")
        # FP32 vector addition on the first 256 elements of the same buffer.
        ptx = b"""
.version 7.0
.target sm_75
.address_size 64
.visible .entry add_one(.param .u64 p) {
    .reg .b32 r;
    .reg .b64 a,b;
    .reg .f32 f;
    ld.param.u64 a,[p];
    mov.u32 r,%tid.x;
    mul.wide.u32 b,r,4;
    add.u64 a,a,b;
    ld.global.f32 f,[a];
    add.rn.f32 f,f,0f3F800000;
    st.global.f32 [a],f;
    ret;
}
"""
        module, kernel = c.c_void_p(), c.c_void_p()
        check(lib.cuModuleLoadData(c.byref(module), ptx))
        check(lib.cuModuleGetFunction(c.byref(kernel), module, b"add_one"))
        vec = (c.c_float * 256)(*range(256))
        check(lib.cuMemcpyHtoD_v2(ptr, vec, c.c_size_t(c.sizeof(vec))))
        args = (c.c_void_p * 1)(c.addressof(ptr))
        check(lib.cuLaunchKernel(kernel, 1, 1, 1, 256, 1, 1, 0, None, args, None))
        check(lib.cuCtxSynchronize())
        check(lib.cuMemcpyDtoH_v2(vec, ptr, c.c_size_t(c.sizeof(vec))))
        if list(vec) != list(range(1, 257)):
            raise RuntimeError("CUDA arithmetic mismatch")
        result.update(context_ms=setup, fp32_add_verified=256, device_buffer_bytes=SIZE)
        return result
    finally:
        check(lib.cuCtxDestroy_v2(ctx))


def cpu():
    buf = c.create_string_buffer(SIZE)
    result = measure(lambda: c.memset(buf, 91, SIZE))
    if buf.raw != b"[" * SIZE:
        raise RuntimeError("CPU fill mismatch")
    return result


def inventory():
    ram = (c.c_uint64 * 8)()
    ram[0] = c.sizeof(ram)
    if not c.windll.kernel32.GlobalMemoryStatusEx(c.byref(ram)):
        raise c.WinError()
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                        r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
        model = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    winmm = c.windll.winmm
    audio = {}
    for direction in ("In", "Out"):
        count = getattr(winmm, f"wave{direction}GetNumDevs")()
        names = []
        for index in range(count):
            buf = c.create_string_buffer(84 if direction == "Out" else 80)
            code = getattr(winmm, f"wave{direction}GetDevCapsW")(index, buf, len(buf))
            names.append(f"error {code}" if code else c.wstring_at(c.addressof(buf)+8, 32).rstrip("\0"))
        audio[direction] = names
    info = subprocess.check_output(["nvidia-smi", "--query-gpu=name,memory.total,driver_version",
                                    "--format=csv,noheader"], text=True).strip()
    return dict(windows=platform.platform(), python=platform.python_version(), cpu=model,
                ram_bytes=ram[1], free_disk_bytes=shutil.disk_usage(ROOT).free,
                gpu=info, audio=audio)


def main():
    if Path(sys.prefix).resolve() != ROOT / ".venv" or sys.prefix == sys.base_prefix:
        raise SystemExit("Run with the project .venv interpreter")
    report = dict(utc=datetime.now(timezone.utc).isoformat(), hardware=inventory(),
                  workload="uint8 fill, batch 1", bytes_per_fill=SIZE, warmups=10,
                  repetitions=100, cpu=cpu(), cuda=gpu())
    counters = (c.c_uint64 * 9)()
    counters[0] = c.sizeof(counters)
    if c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(-1), counters, c.sizeof(counters)):
        report["peak_process_working_set_bytes"] = counters[1]
    folder = ROOT / "reports" / "local"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "hardware.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    lines = ["# Synthetic buffer fills", "", report["utc"], "",
             "32 MiB per fill. Transfers and verification excluded. No speech inference.", "",
             "| Device | First ms | Median ms | P95 ms | Effective GB/s |",
             "| --- | ---: | ---: | ---: | ---: |"]
    for name in ("cpu", "cuda"):
        row = report[name]
        lines.append(f"| {name} | {row['first_ms']:.4f} | {row['median_ms']:.4f} | "
                     f"{row['p95_ms']:.4f} | {row['effective_GB_s']:.2f} |")
    lines.extend(["", "All 256 CUDA FP32 additions and both full buffers verified."])
    (folder / "hardware.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
