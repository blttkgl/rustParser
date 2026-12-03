import io
import tempfile
import unittest
from pathlib import Path

from openfoam_log import export_csv, parse_log, plot


class LogTests(unittest.TestCase):
    def test_records_and_csv_include_every_iteration(self):
        records = parse_log(Path("tests/sample.log"))
        output = io.StringIO(newline="")
        export_csv(records, output)
        self.assertEqual(
            output.getvalue(),
            "time,field,initial_residual,final_residual\n"
            "5e-06,Ux,1,2e-05\n"
            "5e-06,p,0.5,1e-06\n"
            "5e-06,Ux,0.01,0\n"
            "0.01,Ux,0.2,1e-08\n",
        )

    def test_plot_is_svg(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "plot.svg"
            plot(parse_log(Path("tests/sample.log")), output)
            self.assertIn("<svg", output.read_text())

    def test_plot_rejects_all_zero_initial_residuals(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "no positive"):
                plot([("0", "p", "0", "0")], Path(directory) / "plot.svg")

    def test_invalid_input_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "log"
            for content in (
                "Time = 1\nSolving for Ux, Initial residual = nope, Final residual = 1\n",
                "Time = 1\nSolving for Ux, Initial residual = 1, Final residual = nan\n",
                "Time = 1\nSolving for Ux, Initial residual = -1, Final residual = 1\n",
                "Time = 1\nSolving for Ux, Initial residual = 1\n",
                "Time = 1\n",
            ):
                with self.subTest(content=content):
                    path.write_text(content)
                    with self.assertRaises(ValueError):
                        parse_log(path)


if __name__ == "__main__":
    unittest.main()
