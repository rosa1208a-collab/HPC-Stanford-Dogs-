import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import experimentos


class PreconditionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.dataset = tempfile.TemporaryDirectory()
        self.dataset_path = Path(self.dataset.name)
        self.patches = [
            patch.object(experimentos, "DATASET_LOCAL", self.dataset_path),
            patch.object(experimentos.shutil, "which", return_value="/usr/bin/kubectl"),
        ]
        for mocked in self.patches:
            mocked.start()
            self.addCleanup(mocked.stop)

    def tearDown(self) -> None:
        self.dataset.cleanup()

    def mock_cluster(self, context: str = "kind-stanford-dogs") -> None:
        outputs = [
            subprocess.CompletedProcess("kubectl", 0, f"{context}\n", ""),
            subprocess.CompletedProcess("kubectl", 0, "node/worker Ready\n", ""),
            subprocess.CompletedProcess("kubectl", 0, "nodes ready\n", ""),
        ]
        mocked_sh = patch.object(experimentos, "sh", side_effect=outputs)
        self.sh = mocked_sh.start()
        self.addCleanup(mocked_sh.stop)

    def test_rejects_an_unavailable_context_before_checking_the_dataset(self) -> None:
        self.mock_cluster("minikube")

        with self.assertRaisesRegex(RuntimeError, "kind-stanford-dogs"):
            experimentos.comprobar_precondiciones()

        self.assertEqual(self.sh.call_count, 1)

    def test_rejects_missing_images(self) -> None:
        self.mock_cluster()

        with self.assertRaisesRegex(RuntimeError, "5000 imágenes"):
            experimentos.comprobar_precondiciones()

    def test_accepts_ready_cluster_and_exact_dataset(self) -> None:
        self.mock_cluster()
        for index in range(5000):
            (self.dataset_path / f"image-{index:04}.jpg").touch()

        experimentos.comprobar_precondiciones()


if __name__ == "__main__":
    unittest.main()
