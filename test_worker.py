import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from worker import assign_images, block_for_task


class BlockDistributionTests(unittest.TestCase):
    def test_four_indices_cover_every_image_once(self) -> None:
        images = [Path(f"image-{index:02}.jpg") for index in range(11)]
        blocks = [block_for_task(images, index, 4) for index in range(4)]

        self.assertEqual([len(block) for block in blocks], [2, 3, 3, 3])
        self.assertEqual([path for block in blocks for path in block], images)

    def test_empty_work_is_valid_when_tasks_outnumber_images(self) -> None:
        images = [Path("only.jpg")]

        self.assertEqual(block_for_task(images, 0, 4), [])
        self.assertEqual(block_for_task(images, 3, 4), images)

    def test_rejects_an_index_outside_the_job(self) -> None:
        with self.assertRaises(ValueError):
            block_for_task([], 4, 4)


class StrategyDistributionTests(unittest.TestCase):
    def test_strategies_assign_each_file_once_across_sixteen_tasks(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            images = []
            for index in range(37):
                image = root / f"image-{index:02}.jpg"
                image.write_bytes(b"x" * (index + 1))
                images.append(image)

            for strategy in ("block", "cyclic", "lpt"):
                with self.subTest(strategy=strategy):
                    assigned = [
                        path
                        for index in range(16)
                        for path in assign_images(images, index, 16, strategy)
                    ]
                    self.assertEqual(len(assigned), len(images))
                    self.assertEqual(set(assigned), set(images))


if __name__ == "__main__":
    unittest.main()
