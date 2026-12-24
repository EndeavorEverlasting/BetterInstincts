"""Portable *static* guard; does not claim PowerShell execution or Sims certification."""
from pathlib import Path
import unittest


class WindowsBIBSourceTests(unittest.TestCase):
    def test_read_only_local_native_probe_exists(self):
        path = Path(__file__).resolve().parents[1] / 'scripts' / 'windows_bib_native_certification.ps1'
        source = path.read_text(encoding='utf-8')
        for part in ('Get-Process -Id', 'Get-FileHash', 'NativeEventReceiptPath',
                     'EA_NATIVE_CALLBACK', 'native_feed_independently_verified = $false',
                     'GAME_PROCESS_NOT_OBSERVED', 'UNMATCHED_OR_EMPTY_EVENT_RECEIPT',
                     'INSTALLED_MOD_SHA_MISMATCH', 'ConvertFrom-Json'):
            self.assertIn(part, source)
        for forbidden in ('Start-Process ', 'Stop-Process ', 'Remove-Item ', 'Set-Item ',
                          'Invoke-Expression ', 'SendKeys', 'SendInput', 'SetForegroundWindow'):
            self.assertNotIn(forbidden, source)


if __name__ == '__main__':
    unittest.main()
