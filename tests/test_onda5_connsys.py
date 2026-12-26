import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]
                       / "lab/swarm/onda5-connsys"))
import checker
import matrix
import nmea

class Checker(unittest.TestCase):
    def test_fixtures(self):
        for name, m in matrix.FIXTURES.items():
            errs = checker.check(m)
            if name.startswith("pass-"):
                self.assertEqual(errs, [], name)
            else:
                self.assertTrue(errs, name)

    def test_dupla_posse_mensagem(self):
        errs = checker.check(matrix.FIXTURES["fail-dupla-posse-core"])
        self.assertTrue(any("dupla posse" in e for e in errs))

class NMEA(unittest.TestCase):
    def test_gga(self):
        r = nmea.parse("$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,*47")
        self.assertTrue(r["fix"])
        self.assertAlmostEqual(r["lat"], 48.1173, places=4)
        self.assertAlmostEqual(r["lon"], 11.516667, places=5)
        self.assertEqual(r["sats"], 8)

    def test_rmc(self):
        r = nmea.parse("$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A")
        self.assertTrue(r["fix"])
        self.assertEqual(r["speed_kn"], 22.4)

    def test_sem_fix(self):
        body = "GPGGA,123519,,,,,0,00,,,M,,M,,"
        s = "$%s*%02X" % (body, nmea.checksum(body))
        self.assertFalse(nmea.parse(s)["fix"])

    def test_checksum_ruim(self):
        with self.assertRaises(nmea.NMEAError):
            nmea.parse("$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,*00")

    def test_sem_checksum_e_tipo(self):
        for bad in ("$GPGGA,123519", "$GPXXX,1*00", "lixo",
                    "$GPGGA," + "1" * 90 + "*00"):
            with self.assertRaises(nmea.NMEAError):
                nmea.parse(bad)

    def test_stream_fail_closed(self):
        with self.assertRaises(nmea.NMEAError):
            nmea.parse_stream(
                "$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A\nlixo")

    def test_gsa_gsv_vtg_gll(self):
        for body in ("GPGSA,A,3,04,05,,09,12,,,,,,,,1.8,1.0,1.5",
                     "GPGSV,2,1,08,01,40,083,46,02,17,308,41",
                     "GPVTG,054.7,T,034.4,M,005.5,N,010.2,K",
                     "GPGLL,4916.45,N,12311.12,W,225444,A"):
            r = nmea.parse("$%s*%02X" % (body, nmea.checksum(body)))
            self.assertEqual(r["type"], body[2:5])

if __name__ == "__main__":
    unittest.main()
