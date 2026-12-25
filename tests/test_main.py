import contextlib
import io
import os
import unittest
from unittest.mock import MagicMock, patch

from selenium.webdriver.common.by import By

import main


COMPANY = 'Banco Uno'
OTHER_COMPANY = 'Banco Uno Seguros'
NO_RESULTS = 'Sin resultados'


class FakeDriver:
    '''
    Simula el navegador: entrega siempre el mismo elemento para cada selector
    y los resultados definidos para cada compañía buscada.
    '''

    def __init__(self, results):
        self.results = results
        self.elements = {}
        self.options = []
        self.search = None
        search_field = self.find_element(By.CLASS_NAME, 'select2-search__field')
        search_field.send_keys.side_effect = self.set_search

    def set_search(self, company):
        self.search = company

    def get(self, url):
        pass

    def find_element(self, by, value):
        return self.elements.setdefault((by, value), MagicMock(name=value))

    def find_elements(self, by, value):
        options = [MagicMock(text=text) for text in self.results[self.search]]
        self.options.extend(options)
        return options

    def clicked_options(self):
        return [option.text for option in self.options if option.click.called]


class BlockCases:
    '''
    Casos comunes a ambos métodos de bloqueo.
    '''

    def run_block(self, results):
        self.driver = FakeDriver(results)
        no_molestar = main.NoMolestar.__new__(main.NoMolestar)
        no_molestar.driver = self.driver
        no_molestar.session_key = 'clave'
        no_molestar.telephone = '+56912345678'
        no_molestar.companies = list(results)
        no_molestar.companies_entered = 0
        output = io.StringIO()
        # Sin colores, para comparar el texto aunque se defina FORCE_COLOR
        with patch('main.WebDriverWait'), patch.dict(os.environ, {'NO_COLOR': '1'}), \
                contextlib.redirect_stdout(output):
            os.environ.pop('FORCE_COLOR', None)
            self.block(no_molestar)
        self.output = output.getvalue()
        return no_molestar

    def clicks(self, selector):
        return self.driver.find_element(*selector).click.call_count

    def assert_nothing_entered(self, no_molestar):
        self.assertEqual(no_molestar.companies_entered, 0)
        self.assertEqual(self.driver.clicked_options(), [])
        self.assertEqual(self.clicks(self.add_button), 0)
        for button in self.submit_buttons:
            self.assertEqual(self.clicks(button), 0)
        # Un clic abre el buscador y el segundo lo cierra
        self.assertEqual(self.clicks((By.ID, 'select2-empresas-container')), 2)
        self.assertNotIn('con éxito', self.output)
        self.assertIn('No se ingresó ninguna compañía', self.output)

    def test_exact_match(self):
        '''La coincidencia exacta se selecciona aunque no sea la primera.'''
        no_molestar = self.run_block({COMPANY: [OTHER_COMPANY, COMPANY]})

        self.assertEqual(no_molestar.companies_entered, 1)
        self.assertEqual(self.driver.clicked_options(), [COMPANY])
        self.assertEqual(self.clicks(self.add_button), 1)
        for button in self.submit_buttons:
            self.assertEqual(self.clicks(button), 1)
        self.assertIn('¡1 compañías bloqueadas con éxito!', self.output)

    def test_no_results(self):
        '''Una compañía sin resultados no se ingresa.'''
        no_molestar = self.run_block({COMPANY: [NO_RESULTS]})

        self.assert_nothing_entered(no_molestar)
        self.assertIn(f'No encontrado: {COMPANY}', self.output)

    def test_near_match(self):
        '''Un nombre más largo, más corto o con otras mayúsculas se omite y se informa.'''
        cases = [
            (COMPANY, OTHER_COMPANY),
            (OTHER_COMPANY, COMPANY),
            (COMPANY, COMPANY.upper()),
        ]
        for company, result in cases:
            with self.subTest(company=company, result=result):
                no_molestar = self.run_block({company: [result]})

                self.assert_nothing_entered(no_molestar)
                self.assertIn(f'Omitido, sin coincidencia exacta: {company}', self.output)
                self.assertIn(f'(no se agregó): {result}', self.output)

    def test_mixed_results(self):
        '''Solo se cuentan las compañías ingresadas, y el recorrido continúa.'''
        no_molestar = self.run_block({
            COMPANY: [OTHER_COMPANY],
            'Inexistente': [NO_RESULTS],
            'Tienda Dos': ['Tienda Dos'],
        })

        self.assertEqual(no_molestar.companies_entered, 1)
        self.assertEqual(self.driver.clicked_options(), ['Tienda Dos'])
        self.assertEqual(self.clicks(self.add_button), 1)
        self.assertIn('¡1 compañías bloqueadas con éxito!', self.output)


class TelephoneAlreadyAddedTest(BlockCases, unittest.TestCase):
    add_button = (By.CLASS_NAME, 'agrega_canal')
    submit_buttons = [(By.XPATH, '/html/body/div/form/div/div/div[3]/button')]

    def block(self, no_molestar):
        no_molestar._block_telephone_already_added('1')


class NewTelephoneTest(BlockCases, unittest.TestCase):
    add_button = (By.ID, 'ingresar-empresa')
    submit_buttons = [(By.ID, 'fake-continuar'), (By.ID, 'finalizar')]

    def block(self, no_molestar):
        no_molestar._block_new_telephone()


if __name__ == '__main__':
    unittest.main()
