from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from jetson.ista130 import bundle, link


class Scheduler(unittest.TestCase):
    def test_packaging(self):
        for control, pin in bundle.PINS.items():
            with TemporaryDirectory() as tmp:
                out = Path(tmp)/'test'
                bundle.build(out,control)
                subprocess.run(['bash','-n',out/'run'],check=True)
                run = (out/'run').read_text()
                self.assertEqual(run.count('\narm '),6)
                self.assertIn(pin,run)
                self.assertEqual(run.count('\nowner_idle\n'),2)
                self.assertIn('trap restore EXIT',run)
                for p in out.glob('*.py'):
                    compile(p.read_text(),p.name,'exec')
                trial = (out/'trial.py').read_text()
                self.assertIn(f"GPU = ROOT/'{control}/full'",trial)
                self.assertIn("HERE/'full/libllama.so.1' if mode == 'new'",trial)
                self.assertNotIn("cuda = HERE/'full'",trial)
                self.assertIn('Changed specialist answer',trial)

    def test_pins(self):
        with self.assertRaises(ValueError):
            link.patch('different')
        with self.assertRaises(KeyError):
            bundle.build(None,'unknown')

    def test_scope_and_invalidation(self):
        with TemporaryDirectory() as tmp:
            exe = Path(tmp)/'probe'
            subprocess.run(['c++','-std=c++17','-Wall','-Werror','-I',bundle.HERE,
                            '-x','c++','-','-o',exe],input=r"""
#include <array>
#include <cassert>
#include <memory>
#include <unordered_map>
struct llama_context {};
struct llm_graph_result {};
using llm_graph_result_ptr = std::unique_ptr<llm_graph_result>;
using ggml_backend_sched_ptr = std::unique_ptr<int>;
int syncs = 0;
void ggml_backend_sched_synchronize(int *s){assert(*s==2);++syncs;}
#include "cache.inc"
int main() {
    llama_context a, b;
    auto sched = std::make_unique<int>(1);
    std::array<llm_graph_result_ptr,2> results;
    results[0] = std::make_unique<llm_graph_result>();
    auto *active = results[0].get();
    auto *before = active;
    auto &alt = state130(&a);
    alt.scheduler = std::make_unique<int>(2);
    alt.results[0] = std::make_unique<llm_graph_result>();
    assert(&alt != &state130(&b));
    try {
        scoped130 guard(&alt,sched,results,active);
        assert(*sched==2 && !active && alt.active==before);
        active = results[0].get();
        throw 1;
    } catch (int) {}
    assert(*sched==1 && active==before && results[0].get()==before);
    {
        scoped130 guard(&alt,sched,results,active);
        assert(*sched==2 && active==results[0].get() && active!=before);
    }
    { scoped130 guard(nullptr,sched,results,active); assert(*sched==1); }
    discard130(&b);
    discard130(&a);
    discard130(&a);
    assert(syncs==1 && states130.empty());
}
""",text=True,check=True)
            subprocess.run([exe],capture_output=True,check=True)
