"""Small signed-overflow tests independent of the SV-Benchmarks filenames and labels."""
import shutil
import subprocess

import pytest

pytest.importorskip('llvmlite.binding')
pytest.importorskip('z3')
from llmloop.overflow_chc import check

pytestmark = pytest.mark.skipif(not shutil.which('clang'), reason='requires clang')
PRELUDE = 'extern int __VERIFIER_nondet_int(void);\n'


def analyze(tmp_path, program, **kwargs):
    path = tmp_path / 'input.c'
    path.write_text(PRELUDE + program)
    return check(path, **kwargs)


@pytest.mark.parametrize('program', [
    'int main(){int n=__VERIFIER_nondet_int(); if(n<1)n=1; return n-1;}',
    'int main(){int n=__VERIFIER_nondet_int(); while(n>0)n--; return n;}',
    'int main(){int x=__VERIFIER_nondet_int(); if(x<0||x>8)return 0; return x*2;}',
    'int dec(int n){return n-1;} int main(){int k=__VERIFIER_nondet_int();'
    ' if(k<0)return 0; return dec(k);}',
    'int main(){int a[3]; a[1]=__VERIFIER_nondet_int(); while(a[1]>0)a[1]--;return 0;}',
    'int main(){int n=__VERIFIER_nondet_int(); return n/2+1;}',
    'int main(){unsigned x=0; return x-1;}',
    'int f(int n){if(n<=0)return 0;return f(n-1);} int main(){return f(__VERIFIER_nondet_int());}',
])
def test_safe(tmp_path, program):
    result = analyze(tmp_path, program)
    assert result['status'] == 'TRUE' and result['reason'] == 'unsat', result


@pytest.mark.parametrize('program', [
    'int main(){int x=__VERIFIER_nondet_int();return x+1;}',
    'int main(){int x=__VERIFIER_nondet_int();return -x;}',
    'int main(){int x=__VERIFIER_nondet_int();return x/(-1);}',
    'int main(){int x=__VERIFIER_nondet_int();return x%(-1);}',
    'int main(){int n=__VERIFIER_nondet_int(); while(n-- > 0){}return 0;}',
    'int main(){int n=__VERIFIER_nondet_int(); if(n>0&&n+1>0)return 1;return 0;}',
    'int bad(int x){return x*2;} int main(){return bad(__VERIFIER_nondet_int());}',
    'int f(int x){return x;} int main(){return f(__VERIFIER_nondet_int())+1;}',
    'int main(){int x=__VERIFIER_nondet_int();int *p=&x; if(*p>0){*p=(-2147483647-1);'
    ' (*p)--;}return 0;}',
    'int main(){int a[2]={1,2147483647};int i=0;if(a[i]<5){i=1;a[i]++;}return 0;}',
    'void change(int *p){*p=2147483647;} int main(){int x=0;if(x<1){change(&x);x++;}return x;}',
    'int main(){int x=__VERIFIER_nondet_int();if(x>=0||x<0)return x+1;return 0;}',
    'int main(){int x;while(x>=0)x--;return x;}',
    'extern int mystery(int);int main(){return mystery(42);}',
    'int main(){return 2147483647+1;}',
    'int main(){int x=__VERIFIER_nondet_int();return 1<<x;}',
    '__attribute__((no_sanitize("undefined"))) int main(){return __VERIFIER_nondet_int()+1;}',
    'int main( {',
])
def test_unsafe_or_unsupported_never_certified(tmp_path, program):
    result = analyze(tmp_path, program)
    assert result['status'] == 'UNKNOWN', result


def test_dump_replays(tmp_path):
    query = tmp_path / 'q.smt2'
    result = analyze(tmp_path, 'int main(){int x=__VERIFIER_nondet_int();if(x<5)x++;return x;}',
                     dump=query)
    assert result['status'] == 'TRUE' and result['checks'] > 0
    assert '(query overflow)' in query.read_text()
    if shutil.which('z3'):
        assert subprocess.check_output(['z3', str(query)], text=True, timeout=10).strip() == 'unsat'


def test_compiler_unavailable(tmp_path):
    result = analyze(tmp_path, 'int main(){return 0;}', clang='/nonexistent/clang')
    assert result['status'] == 'UNKNOWN'


@pytest.mark.parametrize('program', [
    'int main(){int a[4];while(a[3]>=0)a[3]--;return 0;}',
    'extern void* malloc(unsigned long);int main(){int *p=malloc(sizeof(int));'
    'while(*p>=0)(*p)--;return 0;}',
    'int main(){int a[2];a[0]=0;while(a[1]>=0)a[1]--;return 0;}',
])
def test_no_read_reuse_without_initialization(tmp_path, program):
    assert analyze(tmp_path, program)['status'] == 'UNKNOWN'


def test_export_without_check_sites(tmp_path):
    query = tmp_path / 'trivial.smt2'
    result = analyze(tmp_path, 'int main(){return 0;}', dump=query)
    assert result['status'] == 'TRUE' and result['checks'] == 0
    assert query.read_text().count('(declare-rel overflow ())') == 1
    if shutil.which('z3'):
        assert subprocess.check_output(['z3', str(query)], text=True, timeout=10).strip() == 'unsat'
