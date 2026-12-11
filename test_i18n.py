"""Testes da tabela de idiomas: um texto faltando ou um {campo} trocado só quebraria em tempo de execução,
e só no idioma errado — ninguém veria até um usuário de espanhol abrir a tela.

    .venv\\Scripts\\python -m unittest -v
"""
import unittest

import i18n
from classificador import CATEGORIAS


class TestTextos(unittest.TestCase):
    def test_todo_texto_tem_os_tres_idiomas(self):
        for key, texts in i18n.TEXTS.items():
            self.assertEqual(len(texts), len(i18n.LANGS), key)
            for text in texts:
                self.assertTrue(text.strip(), key)

    def test_mesmos_campos_em_todos_os_idiomas(self):
        # t() passa os mesmos kwargs para qualquer idioma: campo a mais = KeyError, a menos = valor some
        for key, texts in i18n.TEXTS.items():
            en = i18n.placeholders(texts[0])
            for text in texts[1:]:
                self.assertEqual(i18n.placeholders(text), en, key)

    def test_padrao_ingles_e_codigo_invalido_cai_no_ingles(self):
        try:
            i18n.set_lang("pt")
            self.assertEqual(i18n.t("cat_passou"), "PASSOU DO PONTO")
            i18n.set_lang("xx")
            self.assertEqual(i18n.t("cat_passou"), "OVERSHOT")
        finally:
            i18n.set_lang(i18n.load_config().get("lang", "en"))

    def test_toda_categoria_tem_rotulo(self):
        # categoria nova no classificador sem rótulo quebraria o overlay no 1º tiro dela
        for c in CATEGORIAS:
            self.assertIn(f"cat_{c}", i18n.TEXTS)

    def test_decimal_segue_o_idioma(self):
        try:
            i18n.set_lang("en")
            self.assertEqual(i18n.num(1.25, 1), "1.2")
            i18n.set_lang("pt")
            self.assertEqual(i18n.num(1.25, 1), "1,2")
        finally:
            i18n.set_lang(i18n.load_config().get("lang", "en"))


if __name__ == "__main__":
    unittest.main()
