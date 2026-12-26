import contextlib
import importlib
import io
import sys
import tempfile
import unittest
from unittest.mock import patch


class StartupTest(unittest.TestCase):
    '''
    Comprueba que ambos módulos se importan y crean el navegador con el
    gestor de drivers incluido en Selenium.
    '''

    def create(self, module_name, **kwargs):
        # scrapper.py lee los argumentos de la consola al importarse
        with patch.object(sys, 'argv', [f'{module_name}.py']):
            module = importlib.import_module(module_name)
        with patch.object(module.webdriver, 'Chrome') as chrome, \
                patch.object(module, 'dotenv_values', return_value={}), \
                contextlib.redirect_stdout(io.StringIO()):
            no_molestar = module.NoMolestar(**kwargs)
        chrome.assert_called_once_with()
        self.assertIs(no_molestar.driver, chrome.return_value)

    def test_main(self):
        '''main.py inicia el navegador.'''
        with patch('main.NoMolestar.read_companies', return_value=set()):
            self.create('main')

    def test_scrapper(self):
        '''scrapper.py inicia el navegador.'''
        with tempfile.TemporaryDirectory() as folder:
            self.create('scrapper', folder=folder)


if __name__ == '__main__':
    unittest.main()
