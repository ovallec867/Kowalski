"""La suite normal no necesita Docker ni acceso a la red."""
import json
import os
import subprocess
import unittest
from unittest.mock import patch

import repo_forms as forms

MATH = {"util.py": b"def sumar(a: int, b: int) -> int:\n    return a+b"}


class FormTests(unittest.TestCase):
    def test_no_execution_during_discovery(self):
        code = b'''
raise RuntimeError("El host no debe ejecutar este codigo")
"""
def ejemplo(texto: str):
    pass
"""
class Objeto:
    def metodo(x: int): pass

@decorador()
def decorada(x: int): pass
def _privada(): pass
async def asincrona(): pass
def tipada(
   x: float, # comentario
   listo: bool,
   texto: str
) -> str:
    return texto
def sin_parametros(): return "hola"
'''
        files = MATH | {"demo.py": code}
        with patch("repo_forms.shutil.which") as docker, patch("subprocess.Popen") as launch:
            self.assertEqual(forms.forms(files), [
                {"name": "util.sumar", "params": [{"name": "a", "type": "int"},
                                                  {"name": "b", "type": "int"}]},
                {"name": "demo.tipada", "params": [{"name": "x", "type": "float"},
                                                   {"name": "listo", "type": "bool"},
                                                   {"name": "texto", "type": "str"}]},
                {"name": "demo.sin_parametros", "params": []},
            ])
            docker.assert_not_called()
            launch.assert_not_called()

    def test_restrict_files_and_signatures(self):
        files = {name: MATH["util.py"] for name in (
            "setup.py", "test_demo.py", "foo/util.py", "../util.py", "b\\a.py",
            "uno.txt", "_aux.py", ".py", "a-b.py", "foo.bar.py", "foo.py\x00")}
        files["bad.py"] = b"\xff"
        files["huge.py"] = MATH["util.py"] + b" " * 32769
        files["malformed.py"] = b"def f(\n"
        files["demo.py"] = b'''
def variadic(*args): pass
def dynamic(nombre: tipo()): pass
def untyped(x): pass
def invalid(a: int, a: float): pass
def options(x: int=1): pass
def mapping(x: dict): pass
def many(a:int,b:int,c:int,d:int,e:int,f:int,g:int,h:int,i:int): pass
def twice(): return 1
def twice(): return 2
'''
        self.assertEqual(forms.forms(files), [])
        self.assertEqual(len(forms.forms({f"util{i}.py": MATH["util.py"] for i in range(80)})), 24)

    def test_revalidate_all_inputs_before_docker(self):
        files = MATH | {"demo.py": b"def test(a: float, b: bool): pass\ndef text(a: str): pass"}
        with patch("repo_forms.shutil.which") as docker:
            for name, args in [
                ("util.sumar", []), ("util.sumar", {"a": "1"}),
                ("util.sumar", {"a": "1", "b": "2", "c": "3"}),
                ("util.sumar", {"a": "1+1", "b": "2"}), ("util.sumar", {"a": 1, "b": "2"}),
                ("../util.sumar", {"a": "1", "b": "2"}), ("demo.text", {"a": "x" * 2049}),
                ("demo.test", {"a": "NaN", "b": "sí"}), ("demo.test", {"a": "1e9999", "b": "no"}),
                ("demo.test", {"a": "0.1", "b": "quizás"}),
            ]:
                with self.subTest(name=name), self.assertRaises(ValueError):
                    forms.invoke(files, name, args)
            docker.assert_not_called()

    def test_only_chosen_source_and_validated_values_are_sent(self):
        source = "def ejemplo(s: str, x: float, flag: bool): return s"
        text = "'\n</script> & ñ"
        files = MATH | {"other.py": source.encode()}
        with patch("repo_forms.shutil.which", return_value="docker"), \
                patch("repo_forms._run", return_value=text) as run:
            result = forms.invoke(files, "other.ejemplo", {"s": text, "x": "0,5", "flag": "sí"})
            self.assertEqual(result, text)
            self.assertEqual(json.loads(run.call_args.args[1]),
                             [source, "ejemplo", {"s": text, "x": 0.5, "flag": True}])

    def test_missing_docker_never_falls_back_to_host(self):
        with patch("repo_forms.shutil.which", return_value=None), patch("subprocess.Popen") as launch:
            with self.assertRaisesRegex(RuntimeError, "Docker"):
                forms.invoke(MATH, "util.sumar", {"a": "2", "b": "3"})
            launch.assert_not_called()


@unittest.skipUnless(os.environ.get("KOWALSKI_TEST_DOCKER") == "1", "Docker opcional")
class DockerFormTests(unittest.TestCase):
    def test_real_function_and_isolation(self):
        code = b'''
import os, socket
print("ignored")
def suma(a: int, b: int):
    assert os.getuid() == 65534 and not os.environ
    assert not os.path.exists("/var/run/docker.sock")
    assert all(name == "lo" for n, name in socket.if_nameindex())
    assert os.statvfs("/").f_flag & os.ST_RDONLY
    return a + b
'''
        result = forms.invoke({"mod.py": code}, "mod.suma", {"a": "-2", "b": "7"})
        self.assertEqual(result, "5")

    def test_real_output_limit_and_cleanup_after_timeout(self):
        with self.assertRaisesRegex(RuntimeError, "16 KiB"):
            forms.invoke({"m.py": b"def f(): return 'x' * 100000"}, "m.f", {})
        with patch("repo_forms._TIMEOUT", 2), patch("repo_forms.secrets.token_hex",
                return_value="timeout-fixture-" + str(os.getpid())) as token:
            with self.assertRaisesRegex(RuntimeError, "tiempo"):
                forms.invoke({"m.py": b"import time\ndef f(): time.sleep(30)"}, "m.f", {})
            cmd = ["docker", "ps", "-a", "-q", "--filter", "name=kowalski-py-" + token.return_value]
            self.assertEqual(subprocess.check_output(cmd, timeout=5).strip(), b"")
