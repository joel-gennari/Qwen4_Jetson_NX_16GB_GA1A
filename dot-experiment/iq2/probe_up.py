"""Microbenchmark two arithmetic sign decoders for the fused IQ2_XXS projection."""
from pathlib import Path
import shlex
import subprocess
import sys
import build_iq2 as iq

root = Path(__file__).resolve().parent

def candidate(kind):
    original = (iq.driver.SRC / "vecdotq.cuh").read_text()
    name = "vec_dot_iq2_xxs_q8_1"
    start = original.index("static __device__ __forceinline__ float " + name + "(")
    fn = original[start:original.index("\n}", start)+2].replace(name,"packed_iq2_xxs")
    if kind == "expand":
        fn = iq.replace_once(fn, "const uint32_t signs = unpack_ksigns(aux32 >> (7 * k0 / 2));",
            "const uint8_t low = aux32 >> (7 * k0 / 2);\n"
            "        const uint32_t signs = low ^ ((__popc(low)&1u) << 7);")
    for n,field,selector in [(0,"x","0x08040201"), (1,"y","0x80402010")]:
        if kind == "expand":
            fn = iq.replace_once(fn, f"const int signs{n} = __vcmpne4(signs & {selector}, 0);",
                f"const uint32_t add{n} = (((signs >> {4*n}) & 15u) * 0x204081u) & 0x01010101u;\n"
                f"        const uint32_t signs{n} = 255u * add{n};")
            add = f"add{n}"
        else:
            add = f"(signs{n} & 0x01010101u)"
        fn = iq.replace_once(fn, f"__vsub4(grid_pos.{field} ^ signs{n}, signs{n})",
                              f"int((grid_pos.{field} ^ signs{n}) + {add})")
    return fn

def build(kind, work):
    work.mkdir()
    iq.generate(work)
    header = work/"packed.cuh"
    text = header.read_text()
    a = text.index("static __device__ __forceinline__ float packed_iq2_xxs(")
    header.write_text(text[:a]+candidate(kind)+text[text.index("\n}",a)+2:])
    probe = (root/"parity.cu").read_text()
    probe = iq.replace_once(probe, '    test<GGML_TYPE_IQ2_XS, block_iq2_xs>("IQ2_XS", rng, device_ids);','')
    (work/"probe.cu").write_text(probe)
    template = [x for x in subprocess.check_output(["ninja","-t","commands","ggml-cuda"],
                                cwd=iq.driver.BUILD,text=True).splitlines()
                if " -c " + str(iq.driver.SRC / "mmvq.cu") + " " in x]
    args = shlex.split(template[0])
    args = args[:args.index("-MD")]+["-I"+str(iq.driver.SRC),"-I"+str(work),"probe.cu","-o","probe"]
    assert len(template)==1 and any("sm_87" in x for x in args)
    (work/"command").write_text(shlex.join(args)+"\n")
    subprocess.run(args, cwd=work, check=True)

if __name__=="__main__":
    for signs in range(16):
        bits = (signs * 0x204081) & 0x01010101
        assert 255*bits == sum(255 << (8*i) for i in range(4) if signs & (1<<i))
    for variant in ["expand","add"]:
        out = root / ("up_"+variant)
        print(variant,flush=True)
        if sys.argv[1]=="build":
            build(variant,out)
        elif sys.argv[1]=="verify":
            subprocess.run([str(out/"probe")], cwd=out, check=True)
        else:
            raise ValueError("expected build or verify")
