"""Precision changes must be explicit; the default BF16/auto factory is unchanged."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from rq3.cached_hf import create_backend, create_fp32_backend


class PrecisionFactoryTests(unittest.TestCase):
    def test_float32_diagnostic_is_opt_in_and_records_policy(self):
        fake_cuda = SimpleNamespace(**{name: Mock() for name in ("enable_flash_sdp", "enable_mem_efficient_sdp", "enable_cudnn_sdp", "enable_math_sdp")})
        fake_torch = SimpleNamespace(float32=object(), backends=SimpleNamespace(cuda=fake_cuda),
                                     set_float32_matmul_precision=Mock(),
                                     get_float32_matmul_precision=lambda: "highest")
        backend = SimpleNamespace(metadata={"model_dtype": "torch.float32"})
        with patch.dict("sys.modules", {"torch": fake_torch}), patch(
                "rq3.cached_hf.CachedHFBackend", return_value=backend) as factory:
            self.assertIs(create_fp32_backend("model", "revision"), backend)
            factory.assert_called_once_with("model", "revision", device_map={"": 0}, torch_dtype=fake_torch.float32)
            fake_torch.set_float32_matmul_precision.assert_called_once_with("highest")
            fake_cuda.enable_flash_sdp.assert_called_once_with(False)
            fake_cuda.enable_mem_efficient_sdp.assert_called_once_with(False)
            fake_cuda.enable_cudnn_sdp.assert_called_once_with(False)
            fake_cuda.enable_math_sdp.assert_called_once_with(True)
            self.assertIn("fp32", backend.metadata["scorer_id"])
            self.assertEqual(backend.metadata["float32_matmul_precision"], "highest")
            factory.reset_mock()
            create_backend("model", "revision")
            factory.assert_called_once_with("model", "revision")


if __name__ == "__main__":
    unittest.main()
