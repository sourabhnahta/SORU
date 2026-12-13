import pathlib,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class SecurityGate(unittest.TestCase):
    def test_live_gate_wired(self):
        smoke=(ROOT/'scripts/smoke.ps1').read_text()
        gate=(ROOT/'scripts/verify-sandbox.ps1').read_text()
        self.assertIn('verify-sandbox.ps1',smoke)
        for name in ('OpenProcessToken','GetTokenInformation','IsTokenRestricted','0x1000','throw'):
            self.assertIn(name,gate)
    def test_provenance_before_release(self):
        s=(ROOT/'.github/workflows/build.yml').read_text()
        self.assertLess(s.index('Required signed build provenance'),s.index('gh attestation verify'))
        self.assertLess(s.index('gh attestation verify'),s.index('gh release create'))
        self.assertNotIn("if: vars.SORU_ATTEST",s)
        self.assertIn("vars.SORU_AUTO_RELEASE == 'true'",s)
        self.assertIn('sandbox-report.json',s)
