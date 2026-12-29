# SPDX-License-Identifier: GPL-3.0-or-later
"""A3 a A6, A14 a A17 y L1: el `pyproject.toml`, el flujo de publicación, el enlace al modelo y el README.

Cada regla se prueba primero con casos hechos a mano (el bueno pasa, cada malo falla y dice por qué) y luego con el
repositorio real. La puerta estricta de publicar (`exigir_publicable.py`) es más exigente que A6 y A14, y el repositorio
la pasa.
"""
import re
import tempfile
import unittest
from pathlib import Path

import _repositorio as repo
import _ruta

RAIZ = _ruta.RAIZ
PYPROJECT = RAIZ / "pyproject.toml"
README = RAIZ / "README.md"
FLUJOS = RAIZ / ".github" / "workflows"
SHA = "0123456789abcdef0123456789abcdef01234567"


def _pyproject(**cambios):
    """Un `pyproject.toml` bueno, como texto, con los campos que se cambien (`None` quita la línea)."""
    campos = {"name": '"pupila"', "version": '"0.1.0"', "license": '{ file = "LICENSE" }', "dependencies": "[]"}
    for k, v in cambios.items():
        campos[k] = v
    cuerpo = "".join(f"{k} = {v}\n" for k, v in campos.items() if v is not None)
    return (f"[project]\n{cuerpo}\n[project.urls]\nRepository = \"https://github.com/alguien/pupila\"\n\n"
            "[tool.comfy]\nPublisherId = \"alguien\"\n")


def _datos(**cambios):
    return repo.leer_toml(_pyproject(**cambios))


class Toml(unittest.TestCase):
    def test_lo_que_lee_el_ayudante_es_lo_que_lee_tomllib(self):
        texto = PYPROJECT.read_text(encoding="utf-8")
        mio = repo.leer_toml(texto, forzar_el_minimo=True)
        try:
            import tomllib
        except ImportError:
            self.skipTest("Python 3.10: no hay tomllib; solo queda el lector mínimo")
        self.assertEqual(mio, tomllib.loads(texto))

    def test_el_lector_minimo_entiende_lo_que_usa_el_pyproject(self):
        texto = ('# un comentario\n[project]\nname = "a-b"  # y otro\nn = 3\ndependencies = []\n'
                 'clasif = [\n    "Uno :: Dos",\n    "Tres",\n]\nlicense = { file = "LICENSE" }\nvacio = ""\n\n[tool.comfy]\nPublisherId = "x"\n')
        self.assertEqual(repo.leer_toml(texto, forzar_el_minimo=True),
                         {"project": {"name": "a-b", "n": 3, "dependencies": [], "clasif": ["Uno :: Dos", "Tres"],
                                      "license": {"file": "LICENSE"}, "vacio": ""},
                          "tool": {"comfy": {"PublisherId": "x"}}})

    def test_el_lector_minimo_dice_que_no_entiende_lo_que_no_conoce(self):
        with self.assertRaises(ValueError):
            repo.leer_toml("[project]\nx = 1979-05-27\n", forzar_el_minimo=True)


class A3_Licencia_del_pyproject(unittest.TestCase):
    def test_con_el_fichero_pasa(self):
        self.assertEqual(repo.problemas_de_licencia_del_pyproject(_datos()), [])

    def test_con_el_texto_tambien_pasa(self):
        self.assertEqual(repo.problemas_de_licencia_del_pyproject(_datos(license='{ text = "GPL-3.0-or-later" }')), [])

    def test_con_una_cadena_falla_y_dice_por_que(self):
        r = repo.problemas_de_licencia_del_pyproject(_datos(license='"LICENSE"'))
        self.assertEqual(len(r), 1)
        self.assertIn("license", r[0])
        self.assertIn("{ file = \"LICENSE\" }", r[0])

    def test_sin_licencia_falla(self):
        self.assertEqual(len(repo.problemas_de_licencia_del_pyproject(_datos(license=None))), 1)

    def test_con_otro_fichero_o_una_tabla_vacia_falla(self):
        for malo in ('{ file = "COPYING" }', "{}", '{ file = "LICENSE", text = "x" }'):
            with self.subTest(malo):
                self.assertEqual(len(repo.problemas_de_licencia_del_pyproject(_datos(license=malo))), 1)

    def test_el_repositorio_real_pasa(self):
        self.assertEqual(repo.problemas_de_licencia_del_pyproject(repo.leer_toml(PYPROJECT.read_text(encoding="utf-8"))), [])


class A4_Nombre(unittest.TestCase):
    def test_los_buenos_pasan(self):
        for bueno in ("pupila", "ojos-2", "a_b", "a.b", "p" * 99):
            with self.subTest(bueno[:12]):
                self.assertEqual(repo.problemas_del_nombre(bueno), [])

    def test_los_malos_fallan_cada_uno_por_lo_suyo(self):
        for malo, motivo in (("2pupila", "empieza"), ("a--b", "seguidos"), ("a-_b", "seguidos"), ("ComfyUI-ojos", "comfyui"),
                             ("mi_comfyui", "comfyui"), ("p" * 100, "100"), ("", "vacío"), ("ojos ojos", "carácter"),
                             ("ojoñ", "carácter")):
            with self.subTest(malo[:12]):
                r = repo.problemas_del_nombre(malo)
                self.assertTrue(r)
                self.assertIn(motivo, " ".join(r).lower())

    def test_las_mayusculas_no_son_un_fallo_el_registro_las_compara_sin_ellas(self):
        self.assertEqual(repo.problemas_del_nombre("Pupila"), [])

    def test_lo_que_no_es_un_texto_falla(self):
        self.assertTrue(repo.problemas_del_nombre(None))
        self.assertTrue(repo.problemas_del_nombre(7))

    def test_el_pyproject_real_pasa(self):
        datos = repo.leer_toml(PYPROJECT.read_text(encoding="utf-8"))
        self.assertEqual(repo.problemas_del_nombre(datos["project"].get("name")), [])


class A5_Version(unittest.TestCase):
    def test_la_buena_pasa(self):
        for buena in ("0.1.0", "1.20.300", "0.0.0"):
            self.assertEqual(repo.problemas_de_version(buena), [], buena)

    def test_las_malas_fallan(self):
        for mala in ("0.1", "v1.0.0", "1.0.0.0", "1.0.x", "01.0.0", "1.0.0-beta", "", " 1.0.0", None, 1):
            with self.subTest(str(mala)):
                self.assertEqual(len(repo.problemas_de_version(mala)), 1)

    def test_el_pyproject_real_pasa_y_es_la_0_1_0(self):
        datos = repo.leer_toml(PYPROJECT.read_text(encoding="utf-8"))
        self.assertEqual(datos["project"]["version"], "0.1.0")
        self.assertEqual(repo.problemas_de_version(datos["project"]["version"]), [])


class A6_Repositorio_y_publicador(unittest.TestCase):
    def test_con_los_dos_pasa(self):
        self.assertEqual(repo.problemas_de_publicacion(_datos()), [])

    def test_sin_repository_falla_y_lo_dice(self):
        datos = _datos()
        del datos["project"]["urls"]["Repository"]
        r = repo.problemas_de_publicacion(datos)
        self.assertEqual(len(r), 1)
        self.assertIn("Repository", r[0])

    def test_sin_publisher_id_falla_y_lo_dice(self):
        datos = _datos()
        del datos["tool"]["comfy"]["PublisherId"]
        r = repo.problemas_de_publicacion(datos)
        self.assertEqual(len(r), 1)
        self.assertIn("PublisherId", r[0])

    def test_sin_ninguno_dice_los_dos(self):
        r = repo.problemas_de_publicacion({"project": {}})
        self.assertEqual(len(r), 2)

    def test_vacios_o_en_blanco_cuentan_como_ausentes(self):
        datos = _datos()
        datos["project"]["urls"]["Repository"] = " "
        datos["tool"]["comfy"]["PublisherId"] = ""
        self.assertEqual(len(repo.problemas_de_publicacion(datos)), 2)

    def test_la_url_tiene_que_ser_de_un_repositorio_de_github(self):
        for url in ("http://github.com/alguien/pupila", "https://gitlab.com/alguien/pupila", "https://github.com/alguien",
                    "https://github.com/alguien/pupila/tree/main", "github.com/alguien/pupila"):
            with self.subTest(url):
                datos = _datos()
                datos["project"]["urls"]["Repository"] = url
                self.assertEqual(len(repo.problemas_de_publicacion(datos)), 1)

    def test_el_repositorio_real_pasa(self):
        self.assertEqual(repo.problemas_de_publicacion(repo.leer_toml(PYPROJECT.read_text(encoding="utf-8"))), [])


class A15_Dependencias(unittest.TestCase):
    def test_sin_dependencies_o_vacia_pasa(self):
        self.assertEqual(repo.problemas_de_dependencias(_datos()), [])
        self.assertEqual(repo.problemas_de_dependencias(_datos(dependencies=None)), [])

    def test_con_los_paquetes_prohibidos_falla(self):
        for dep in ('"insightface"', '"insightface==0.7.3"', '"onnxruntime>=1.22"', '"onnxruntime-gpu"', '"comfyui"',
                    '"ComfyUI"', '"insightface ; python_version>\'3.9\'"', '"numpy"', '"torch"'):
            with self.subTest(dep):
                self.assertTrue(repo.problemas_de_dependencias(_datos(dependencies=f"[{dep}]")))

    def test_cualquier_dependencia_falla_porque_la_lista_va_vacia(self):
        r = repo.problemas_de_dependencias(_datos(dependencies='["otra"]'))
        self.assertEqual(len(r), 1)
        self.assertIn("vacía", r[0])

    def test_los_tres_prohibidos_se_nombran(self):
        for dep in ("insightface", "onnxruntime-gpu", "ComfyUI"):
            r = repo.problemas_de_dependencias(_datos(dependencies=f'["{dep}"]'))
            self.assertEqual(len(r), 1, dep)
            self.assertIn("ese paquete no se declara", r[0])

    def test_el_pyproject_real_pasa(self):
        self.assertEqual(repo.problemas_de_dependencias(repo.leer_toml(PYPROJECT.read_text(encoding="utf-8"))), [])

    def test_el_pyproject_real_tiene_lo_recomendado(self):
        p = repo.leer_toml(PYPROJECT.read_text(encoding="utf-8"))
        self.assertEqual(p["project"]["requires-python"], ">=3.10")
        self.assertIn("Operating System :: OS Independent", p["project"]["classifiers"])
        self.assertEqual(p["tool"]["comfy"]["DisplayName"], "Pupila")
        self.assertNotIn("requires-comfyui", p["tool"]["comfy"])
        self.assertNotIn("includes", p["tool"]["comfy"])


class A14_El_flujo(unittest.TestCase):
    BUENO = ("name: Publicar\non:\n  workflow_dispatch:\njobs:\n  publicar:\n    runs-on: ubuntu-latest\n    steps:\n"
             f"      - uses: actions/checkout@{SHA}\n      - uses: Comfy-Org/publish-node-action@{SHA}\n        with:\n"
             "          personal_access_token: ${{ secrets.REGISTRY_ACCESS_TOKEN }}\n")

    def test_el_bueno_pasa(self):
        self.assertEqual(repo.problemas_del_flujo(self.BUENO), [])

    def test_una_version_o_una_rama_en_vez_de_un_commit_falla(self):
        for malo in ("@main", "@master", "@v1", "@v4.1.0", "", "@" + SHA[:39], "@" + SHA + "0", "@" + SHA.replace("0", "g")):
            with self.subTest(malo[:12]):
                r = repo.problemas_del_flujo(self.BUENO.replace("@" + SHA, malo, 1))
                self.assertEqual(len(r), 1)
                self.assertIn("uses", r[0])

    def test_un_token_pegado_falla(self):
        for token in ("ghp_" + "a1" * 18, "github_pat_" + "A1" * 20, "glpat-" + "x" * 20):
            with self.subTest(token[:6]):
                r = repo.problemas_del_flujo(self.BUENO.replace("${{ secrets.REGISTRY_ACCESS_TOKEN }}", token))
                self.assertTrue(r)
                self.assertIn("token", " ".join(r).lower())

    def test_un_token_pegado_falla_aunque_no_este_en_una_clave_de_token(self):
        for token in ("ghp_" + "a1" * 18, "github_pat_" + "A1" * 20, "glpat-" + "x" * 20):
            with self.subTest(token[:6]):
                r = repo.problemas_del_flujo(self.BUENO + f"      - run: echo {token}\n")
                self.assertEqual(len(r), 1)
                self.assertIn("token escrito", r[0])

    def test_una_clave_de_token_con_un_valor_que_no_es_un_secreto_falla(self):
        for malo in ("abc123", '"abc123"', "${{ env.TOKEN }}", "${{ github.token }}"):
            with self.subTest(malo):
                self.assertTrue(repo.problemas_del_flujo(self.BUENO.replace("${{ secrets.REGISTRY_ACCESS_TOKEN }}", malo)))

    def test_un_uses_local_no_lleva_commit_y_vale(self):
        self.assertEqual(repo.problemas_del_flujo(self.BUENO + "      - uses: ./.github/acciones/algo\n"), [])

    def test_una_accion_de_docker_tiene_que_ir_por_su_resumen(self):
        self.assertTrue(repo.problemas_del_flujo(self.BUENO + "      - uses: docker://alpine:3.19\n"))

    def test_un_comentario_no_cuenta(self):
        self.assertEqual(repo.problemas_del_flujo(self.BUENO + "      # uses: algo@main  y un token: ghp_ejemplo\n"), [])

    def test_el_flujo_real_pasa(self):
        ficheros = sorted(FLUJOS.glob("*.yml")) + sorted(FLUJOS.glob("*.yaml"))
        self.assertTrue(ficheros, "falta el flujo en .github/workflows/")
        for f in ficheros:
            with self.subTest(f.name):
                self.assertEqual(repo.problemas_del_flujo(f.read_text(encoding="utf-8")), [])

    def test_el_flujo_real_es_manual_y_pasa_por_la_puerta_antes_de_publicar(self):
        texto = "\n".join(f.read_text(encoding="utf-8") for f in sorted(FLUJOS.glob("*.y*ml")))
        self.assertIn("workflow_dispatch", texto)
        self.assertNotIn("push:", texto)
        self.assertNotIn("pull_request", texto)
        self.assertIn("secrets.REGISTRY_ACCESS_TOKEN", texto)
        self.assertLess(texto.index("exigir_publicable.py"), texto.index("node publish"))

    def test_el_flujo_real_solo_instala_lo_de_la_lista_y_con_sus_huellas(self):
        texto = "\n".join(f.read_text(encoding="utf-8") for f in sorted(FLUJOS.glob("*.y*ml")))
        self.assertEqual(re.findall(r"\binstall\s+(.+)", texto),
                         ["--require-hashes --only-binary :all: -r .github/comfy-cli.txt"])

    def test_la_lista_lleva_la_version_y_la_huella_de_cada_paquete(self):
        lista = (RAIZ / ".github" / "comfy-cli.txt").read_text(encoding="utf-8")
        paquetes = re.split(r"\n(?=[^\s#])", lista.strip())
        self.assertTrue(any(p.startswith("comfy-cli==") for p in paquetes))
        for paquete in paquetes:
            with self.subTest(paquete.split("\n")[0]):
                self.assertRegex(paquete, r"^[a-z0-9.-]+==[0-9][\w.]* \\\n    --hash=sha256:[0-9a-f]{64}\b")

    def test_el_flujo_real_solo_da_la_clave_al_paso_que_publica(self):
        texto = "\n".join(f.read_text(encoding="utf-8") for f in sorted(FLUJOS.glob("*.y*ml")))
        con_clave = [paso for paso in texto.split("      - name: ") if "secrets." in paso]
        self.assertEqual(len(con_clave), 1)
        self.assertIn("node publish", con_clave[0])


class La_puerta_de_publicar(unittest.TestCase):
    """`tests/exigir_publicable.py`: lo que A6 y A14 dejan pasar mientras faltan datos, aquí se exige."""

    def _arbol(self, tmp, pyproject=None, flujo=None):
        raiz = Path(tmp)
        (raiz / ".github" / "workflows").mkdir(parents=True)
        (raiz / "pyproject.toml").write_text(pyproject if pyproject is not None else _pyproject(), encoding="utf-8")
        (raiz / ".github" / "workflows" / "publicar.yml").write_text(
            flujo if flujo is not None else A14_El_flujo.BUENO, encoding="utf-8")
        return raiz

    def test_un_arbol_completo_pasa(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(repo.problemas_para_publicar(self._arbol(tmp)), [])

    def test_los_campos_vacios_no_pasan(self):
        vacio = _pyproject().replace('"https://github.com/alguien/pupila"', '""').replace('PublisherId = "alguien"', 'PublisherId = ""')
        with tempfile.TemporaryDirectory() as tmp:
            r = repo.problemas_para_publicar(self._arbol(tmp, pyproject=vacio))
        self.assertGreaterEqual(len(r), 2)

    def test_un_commit_de_ceros_no_pasa_aunque_A14_lo_deje(self):
        ceros = A14_El_flujo.BUENO.replace(SHA, "0" * 40)
        self.assertEqual(repo.problemas_del_flujo(ceros), [])
        with tempfile.TemporaryDirectory() as tmp:
            r = repo.problemas_para_publicar(self._arbol(tmp, flujo=ceros))
        self.assertEqual(len(r), 2)
        self.assertIn("40 ceros", r[0])

    def test_lo_que_falla_en_a3_a5_o_a15_tampoco_pasa(self):
        for malo in (_pyproject(version='"1.0"'), _pyproject(dependencies='["numpy"]'), _pyproject(name='"2pupila"'),
                     _pyproject(license='"LICENSE"')):
            with tempfile.TemporaryDirectory() as tmp:
                self.assertTrue(repo.problemas_para_publicar(self._arbol(tmp, pyproject=malo)), malo)

    def test_sin_flujo_no_pasa(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = self._arbol(tmp)
            (raiz / ".github" / "workflows" / "publicar.yml").unlink()
            self.assertTrue(repo.problemas_para_publicar(raiz))

    def test_el_programa_existe_y_acaba_con_error_si_hay_problemas(self):
        import subprocess
        import sys
        programa = RAIZ / "tests" / "exigir_publicable.py"
        self.assertTrue(programa.is_file())
        with tempfile.TemporaryDirectory() as tmp:
            raiz = self._arbol(tmp)
            bien = subprocess.run([sys.executable, "-I", str(programa), str(raiz)], check=False, capture_output=True, text=True)
            self.assertEqual((bien.returncode, bien.stdout.strip()), (0, "Listo para publicar."))
            (raiz / "pyproject.toml").write_text(_pyproject(version='"1.0"'), encoding="utf-8")
            mal = subprocess.run([sys.executable, "-I", str(programa), str(raiz)], check=False, capture_output=True, text=True)
            self.assertEqual(mal.returncode, 1)
            self.assertIn("version", mal.stdout)


class A16_Sin_enlace_de_descarga_del_modelo(unittest.TestCase):
    ENLACES = ("https://github.com/deepinsight/insightface/releases/" + "download/v0.7/buffalo_l.zip",
               "http://ejemplo.org/modelos/buffalo_l." + "zip", "https://x.org/a/releases/" + "download/b")

    def _con(self, nombre, texto):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        raiz = Path(tmp.name)
        (raiz / nombre).write_text(texto, encoding="utf-8")
        return raiz

    def test_un_repositorio_sin_enlaces_pasa(self):
        raiz = self._con("a.md", "El modelo se descarga a mano; Pupila no lo baja. Se llama buffalo_l.\n")
        self.assertEqual(repo.problemas_de_descarga(raiz, ["a.md"]), [])

    def test_cada_enlace_falla_en_cualquier_tipo_de_fichero(self):
        for enlace in self.ENLACES:
            for nombre in ("a.md", "a.py", "a.txt", "a.yml"):
                with self.subTest(f"{nombre} {enlace[-12:]}"):
                    raiz = self._con(nombre, f"descargar de {enlace} y listo\n")
                    r = repo.problemas_de_descarga(raiz, [nombre])
                    self.assertEqual(len(r), 1)
                    self.assertTrue(r[0].startswith(f"{nombre}:1:"))

    def test_nombrar_el_zip_sin_enlace_no_es_un_enlace(self):
        raiz = self._con("a.md", "El fichero se llama buffalo_l.zip y tiene 326 MB.\nLas releases/download de GitHub no se usan.\n")
        self.assertEqual(repo.problemas_de_descarga(raiz, ["a.md"]), [])

    def test_un_binario_no_rompe_la_prueba(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        (Path(tmp.name) / "a.png").write_bytes(b"\x89PNG\xff\xfe\x00" * 100)
        self.assertEqual(repo.problemas_de_descarga(Path(tmp.name), ["a.png"]), [])

    def test_el_repositorio_real_pasa(self):
        rutas = repo.ficheros_del_zip(RAIZ)     # lo que lleva el zip: también lo que todavía no se ha añadido, sin lo ignorado
        self.assertGreater(len(rutas), 10)
        self.assertEqual(repo.problemas_de_descarga(RAIZ, rutas), [])


class A17_El_README(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texto = README.read_text(encoding="utf-8")

    def test_el_README_real_pasa(self):
        self.assertEqual(repo.problemas_del_readme(self.texto), [])

    def test_a_cada_cosa_que_falte_la_prueba_la_nombra(self):
        for quitar in repo.EXIGENCIAS_DEL_README:
            with self.subTest(quitar):
                sin = self.texto
                for patron in repo.EXIGENCIAS_DEL_README[quitar]:
                    sin = patron.sub("", sin)
                r = repo.problemas_del_readme(sin)
                self.assertTrue(any(quitar in motivo for motivo in r), f"{quitar}: {r}")

    def test_sin_la_seccion_de_limites_falla_aunque_la_frase_salga_en_el_texto(self):
        sin = "\n".join(l for l in self.texto.split("\n") if not l.lstrip("# ").startswith("Límites conocidos") or not l.startswith("#"))
        self.assertTrue(any("Límites conocidos" in m for m in repo.problemas_del_readme(sin + "\nLímites conocidos, varios.\n")))

    def test_no_dice_nada_que_no_sepa(self):
        # Las cosas sin comprobar se dicen sin comprobar: nada de «garantizado», «compatible con todo» ni «seguro».
        for palabra in ("garantiz", "compatible con todas", "100 %", "sin riesgo"):
            self.assertNotIn(palabra, self.texto.lower())


class L1_Listo_para_publicar(unittest.TestCase):
    def test_el_repositorio_real_pasa_la_puerta_de_publicar(self):
        self.assertEqual(repo.problemas_para_publicar(RAIZ), [])

    def test_el_nombre_y_el_publicador_no_cambian(self):
        # El registro no deja cambiarlos después: con otros, sería otro nodo.
        datos = repo.leer_toml(PYPROJECT.read_text(encoding="utf-8"))
        self.assertEqual(datos["project"]["name"], "pupila")
        self.assertEqual(datos["tool"]["comfy"]["PublisherId"], "josegomezfreelance")


if __name__ == "__main__":
    unittest.main()
