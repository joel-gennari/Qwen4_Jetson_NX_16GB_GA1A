# Private down72 CUDA recipe

Use this to preserve the final patched CUDA sources before a clean rebuild. It avoids having to regenerate the two translation units from historical benchmark outputs. Export reads the original build tree on the qualified Jetson, including its command records and object files. A runtime copied with the [headless installer](HEADLESS.md) lacks those inputs.

## Capture and verify

Use the trusted [standalone helper](rebuild.py) as the ordinary owner with Python 3.10+ and Git. Work outside benchmarks. Choose a fresh private directory outside Git and separate from the runtime. With the trusted script in the current directory, run

```sh
python3 -EsB rebuild.py export --runtime "$HOME/qwen4" "$HOME/down72-recipe"
```

Keep the printed `recipe_sha256` privately and separately. To check a transfer, preserve owner-only permissions and supply that original digest as `RECIPE_SHA256` on the receiving system.

```sh
python3 -EsB rebuild.py verify "$HOME/down72-recipe" --sha256 "$RECIPE_SHA256"
```

Verification checks the file list, modes, owner, recipe digest and six source hashes. A checksum supplied alongside an untrusted copy cannot establish provenance. Never run commands from a received recipe. Keep the entire directory private and out of Git, installers and images. Review the [third-party notices](../THIRD_PARTY.md) before any sharing.

## What the seven files establish

- The [verify13 receipt](../results/2026-12-12/lab-13/dispatch/combined.sha256) pins `mmq-few.cu`, `single.cuh`, `stripe.cuh` and the reference object. The [down72 receipt](../results/2026-12-16/lab-72/build/compile2/link.txt) pins `mmvq.cu`, `packed.cuh`, `tile.cuh`, its reference object and the final CUDA library.
- Export checks those hashes, both command records, the [upstream commit](../snapshots/2026-12-12-boost/upstream) and CUDA `common.cuh`. It does not certify every file in the upstream worktree.
- `recipe.json` records two compiler argument lists and only the final link, each with its working directory relative to the build root. `$RUNTIME/` marks that root inside arguments. The 153 link objects comprise the two pinned objects and 151 stock objects. The latter hashes describe the files present at export. They cannot prove which bytes were linked historically.

## What still needs building

On a separate compatible target, prepare the pinned llama.cpp source and headers, CUDA 12.6 for SM87, host toolchain, CMake and Ninja. Use the [recorded flags](../results/2026-12-12/build.sh) with the pinned commit. The historical clone command follows a moving branch. Rebuild the stock objects and libraries, compare the inventory, then independently review the compile and link steps in a fresh tree. Check the two objects and final library against their receipts. Investigate differences before any new qualification.

The helper never invokes a compiler, linker or server. It exports no binaries, model files or caches. The stock server, r6 router, compact sampler, shortlist, template and weights still need separate provisioning and verification. Follow the [rebuild procedure](../SETUP.md#rebuilding-on-another-jetson) and [boost72 manifest](../jetson/boost72.sha256). Preserve launchers, profiles and current hashes until a separate build passes parity, quality, resource and timing checks.
