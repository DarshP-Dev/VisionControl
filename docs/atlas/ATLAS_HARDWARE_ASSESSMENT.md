# Atlas hardware and software assessment

Host snapshot from the VisionControl Windows workspace on 2026-11-30. Memory, disk and DXGI budgets are point-in-time observations and can vary with session and applications.

| Component | Observed capability and evidence |
|---|---|
| CPU | GenuineIntel Core Ultra 7 155U. Windows topology query returned 12 physical cores; Python/Windows sees 14 logical processors. Intel specifies 2 performance, 8 efficient and 2 low-power efficient cores. [Intel product specifications](https://www.intel.com/content/www/us/en/products/sku/237327/intel-core-ultra-7-processor-155u-12m-cache-up-to-4-80-ghz/specifications.html). |
| System RAM | Win32 `GlobalMemoryStatusEx` returned 16,573,128,704 B usable (15.43 GiB), 2,419,703,808 B available (2.25 GiB at the probe). WMI and `GetPhysicallyInstalledSystemMemory` were access denied, so installed module capacity is unverified. |
| GPU and driver | DXGI and connected-device enumeration both reported Intel Graphics, vendor 0x8086. Active display INF `oem96.inf` reports driver 32.0.101.8831. Microsoft Basic Render Driver was also enumerated as a software adapter. |
| GPU memory | Intel DXGI reported 128 MiB dedicated and an 8.80 GiB shared-system limit. The probe's local-group budget was 8.11 GiB and availability for reservation 4.18 GiB, with zero charged to this probe process. These are OS accounting limits, not a reading of global free VRAM or a guaranteed Atlas allocation. Shared GPU memory competes with the OS and apps. [DXGI budget definitions](https://learn.microsoft.com/en-us/windows/win32/api/dxgi1_4/ns-dxgi1_4-dxgi_query_video_memory_info). |
| Accelerator support | Intel specifies integrated DirectX/OpenCL and an Intel AI Boost NPU for this SKU. OpenVINO CPU/GPU and Windows ML/DirectML or Vulkan are candidates subject to runtime/device verification. NPU driver and actual model compatibility are unverified. NVIDIA CUDA DLL/CLI absent in checked scope; cv2's CUDA device query returned zero. [Intel specifications](https://www.intel.com/content/www/us/en/products/sku/237327/intel-core-ultra-7-processor-155u-12m-cache-up-to-4-80-ghz/specifications.html) · [OpenVINO requirements](https://docs.openvino.ai/nightly/about-openvino/release-notes-openvino/system-requirements.html). |
| Disk | C: had roughly 539 GiB free (`Get-PSDrive`, 578,681,020,416 B at the first probe). |
| Microphone and speakers | PortAudio V19.7.0 reported one Intel Smart Sound microphone-array family and Realtek speakers through MME, DirectSound and WASAPI. MME defaults 44.1 kHz (indices 1/3), WASAPI defaults 48 kHz (input 9/output 8); endpoints expose up to two channels in their direction. WASAPI input accepts mono float32 48 kHz and rejects 16/44.1 kHz. MME input accepts all three queries. No input samples were recorded and no playback was started. |
| Cameras | `pnputil` lists Integrated Camera and Integrated IR Camera as started. Capture by index 0 and 1 failed on MSMF and DirectShow in this session. A UGREEN camera used in historical measurements was not enumerated here. |
| Display | Integrated Monitor, one active primary. Per-monitor-aware Win32 result 1920 × 1200 at 144 DPI (150%). DPI-unaware process logical area reported 1280 × 800. No second physical screen observed. |
| Windows | Windows 11 x64, 26H2, build 26300.9974, edition registry value Core. Verified via Python platform, Windows registry and architecture query. |
| Python and packages | Repo `.venv` is Python 3.13.7 x64. NumPy 2.5.4, OpenCV contrib 5.0.0.93, MediaPipe 1.1.1, Pillow 12.3.0, matplotlib 3.11.2, sounddevice 0.5.6, cffi 2.1.1 and pip 25.2. [Repo pins](../../requirements.txt). `pip check` reported no broken requirements. |
| Additional software | Stdlib Tcl/Tk 8.6, SQLite 3.50.4 with FTS5 available. PySide6, PyAudio, SoXR, SciPy, psutil, ONNX Runtime, OpenVINO, PyTorch, CTranslate2 and llama/ollama Python modules were not found in the venv. Ollama and llama.cpp CLIs were not found on PATH. SAPI voice enumeration returned 0x80045039 in this session. |
| Models | The 7,819,105 B MediaPipe hand model matched the repository's SHA-256. The ignored BlazeFace artifact was absent. Its setup command against the pinned public URL from the repository failed DNS resolution. No LLM was identified within the workspace or accessible runtime scope. No unrelated directories or model caches were searched. |

## Practical feasibility

| Use | Assessment and gate |
|---|---|
| CPU STT | Vosk small and whisper.cpp tiny/base are reasonable first trials. Begin with 2–4 threads, no batch and small context. Measure partial and final quality and latency with vision active. |
| GPU STT | Intel iGPU encoder paths can be evaluated later. CUDA-dependent Faster Whisper acceleration is unavailable in this environment. Intel OpenVINO or Vulkan acceleration needs real load/driver verification and an A/B comparison. |
| Wake and VAD | Single lightweight CPU stream looks feasible. Measure idle duty, false activation and background wake/thermal cost. |
| Local TTS | SAPI and Piper are suitable candidates by design. Verify installed local voice and interruption in the owner desktop session. CPU playback/synthesis should be benchmarked when isolated and concurrent. |
| Local text reasoning | At the observed 2.25 GiB available, reserve headroom and begin with Tier 1. Trial a 1.7B quantized model only when memory permits; 4B requires controlled headroom and profiling. An 8B model is a later benchmark, not a default. |
| Local VLM | Feasible to evaluate a small model on a selected still when memory permits. No continuous VLM budget. Use accessibility/OCR first. |
| Concurrent models | One heavy model active by default. Do not assume concurrent STT, LLM, VLM and vision meet targets. Include OS/iGPU shared memory, workloads, thermal throttling and frame pacing in matched tests. |

## Owner-only checks

1. In the interactive Windows session, open **Task Manager → Performance → Memory** and record Installed and Available. Record **GPU → Dedicated GPU memory, Shared GPU memory** and driver version only. No full reports with adapter IDs or serials are needed.
2. In **Settings → System → Display**, select each display and record resolution and scaling. Verify capture devices in **Settings → Bluetooth & devices → Cameras** and **Settings → Privacy & security → Camera**; close other camera consumers.
3. Inspect the active input in **Settings → System → Sound → Input**, check **Privacy & security → Microphone**, and run `..venv\Scripts\python.exe -B -m sounddevice` from the repo. Confirm activity through the Windows sound meter or the later Atlas audio acceptance command.
4. If an Intel acceleration path is evaluated in a later phase, record the chosen runtime and driver, device enumeration, backend actually used and matched timings. If installed runtimes were outside PATH, report their product/version and models the owner chooses to disclose.

The diagnostics used version metadata, PortAudio enumeration and format checks, PnP class filters, the Win32 memory, CPU and DPI APIs and DXGI. No drivers, inference runtimes, Python packages or large model artifacts were installed.
