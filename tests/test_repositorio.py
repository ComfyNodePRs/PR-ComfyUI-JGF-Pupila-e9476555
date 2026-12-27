# SPDX-License-Identifier: GPL-3.0-or-later
"""A1, A2 y A8: la licencia, las cabeceras y el git aislado de las pruebas.

Se corre desde la raíz del repositorio:
    python3 -m unittest discover -s tests -v
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import _repositorio as repo
import _ruta  # pone src/ y tests/ en la ruta de importación

RAIZ = _ruta.RAIZ
PAQUETE = RAIZ / "src" / "pupila"


class A1_Licencia(unittest.TestCase):
    def test_el_repositorio_trae_el_texto_oficial_de_la_gpl_3(self):
        ruta = RAIZ / "LICENSE"
        self.assertTrue(ruta.is_file(), "falta LICENSE en la raíz del repositorio")
        self.assertEqual(repo.problemas_de_licencia(ruta.read_bytes()), [])

    def test_un_byte_cambiado_de_menos_o_de_mas_falla(self):
        bueno = (RAIZ / "LICENSE").read_bytes()
        for malo in (bueno[:-1], bueno + b"\n", b"X" + bueno[1:]):
            self.assertTrue(repo.problemas_de_licencia(malo))

    def test_otra_licencia_falla(self):
        self.assertTrue(repo.problemas_de_licencia(b"MIT License\n\nPermission is hereby granted, free of charge, ...\n"))


class A2_Cabeceras(unittest.TestCase):
    def test_cada_py_del_paquete_empieza_con_la_cabecera(self):
        ficheros = sorted(PAQUETE.rglob("*.py"))
        self.assertTrue(ficheros, "no hay ningún .py en src/pupila")
        sin_cabecera = [str(f.relative_to(RAIZ)) for f in ficheros
                        if not repo.tiene_cabecera(f.read_text(encoding="utf-8"))]
        self.assertEqual(sin_cabecera, [])

    def test_la_cabecera_buena_pasa(self):
        self.assertTrue(repo.tiene_cabecera("# SPDX-License-Identifier: GPL-3.0-or-later\nimport math\n"))
        self.assertTrue(repo.tiene_cabecera("# SPDX-License-Identifier: GPL-3.0-or-later"))

    def test_sin_cabecera_falla(self):
        self.assertFalse(repo.tiene_cabecera("import math\n"))

    def test_un_fichero_vacio_falla(self):
        self.assertFalse(repo.tiene_cabecera(""))

    def test_otra_licencia_falla(self):
        self.assertFalse(repo.tiene_cabecera("# SPDX-License-Identifier: GPL-3.0-only\n"))
        self.assertFalse(repo.tiene_cabecera("# SPDX-License-Identifier: MIT\n"))

    def test_la_cabecera_tiene_que_ser_la_primera_linea(self):
        self.assertFalse(repo.tiene_cabecera("import math\n# SPDX-License-Identifier: GPL-3.0-or-later\n"))
        self.assertFalse(repo.tiene_cabecera('"""Docstring."""\n# SPDX-License-Identifier: GPL-3.0-or-later\n'))


class A8_El_git_de_las_pruebas_va_aislado(unittest.TestCase):
    @unittest.skipUnless(shutil.which("git"), "no hay git en este sitio")
    def test_el_git_de_las_pruebas_no_lee_la_configuracion_del_usuario(self):
        # Se envenena una «configuración del usuario» de mentira y se comprueba que el entorno aislado no la ve.
        with tempfile.TemporaryDirectory() as casa, tempfile.TemporaryDirectory() as tmp:
            Path(casa, ".gitconfig").write_text("[alias]\n\tzz = status\n", encoding="utf-8")
            base = dict(os.environ, HOME=casa, GIT_CONFIG_GLOBAL=str(Path(casa, ".gitconfig")))
            base.pop("GIT_CONFIG_NOSYSTEM", None)
            sin_aislar = subprocess.run(["git", "config", "--get", "alias.zz"], check=False, capture_output=True, env=base)
            self.assertEqual(sin_aislar.stdout.strip(), b"status")  # la trampa funciona
            aislado = subprocess.run(["git", "config", "--get", "alias.zz"], check=False, capture_output=True,
                                     env=repo.entorno_de_git_aislado(tmp, base))
            self.assertEqual(aislado.stdout.strip(), b"")

    def test_el_entorno_aislado_vive_dentro_de_su_carpeta_temporal(self):
        with tempfile.TemporaryDirectory() as tmp:
            entorno = repo.entorno_de_git_aislado(tmp)
            self.assertEqual(entorno["GIT_CONFIG_GLOBAL"], os.devnull)
            self.assertEqual(entorno["GIT_CONFIG_NOSYSTEM"], "1")
            for clave in ("HOME", "XDG_CONFIG_HOME"):
                self.assertTrue(Path(entorno[clave]).resolve().is_relative_to(Path(tmp).resolve()), clave)

if __name__ == "__main__":
    unittest.main()
