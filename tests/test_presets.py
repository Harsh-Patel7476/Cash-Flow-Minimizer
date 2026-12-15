import unittest
from app import app, PRESETS

class TestPresets(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_all_presets_execution(self):
        for pid, pdata in PRESETS.items():
            res = self.client.post('/api/optimize', json={
                'participants': pdata['participants'],
                'transactions': pdata['transactions']
            })
            self.assertEqual(res.status_code, 200, f"Failed on preset {pid}")
            data = res.json
            self.assertTrue(data['success'])
            
            # Verify balances conservation
            net_sum = sum(b['net_balance'] for b in data['participant_balances'])
            self.assertAlmostEqual(net_sum, 0.0, places=2)

            # In circular debt preset, optimized transactions must be 0
            if pid == 'circular':
                self.assertEqual(data['dashboard']['greedy_optimized_transactions'], 0)
                self.assertEqual(data['dashboard']['exact_optimal_transactions'], 0)

            # In benchmark_dp preset, Greedy is 4 and Exact DP is 3
            if pid == 'benchmark_dp':
                self.assertEqual(data['dashboard']['greedy_optimized_transactions'], 4)
                self.assertEqual(data['dashboard']['exact_optimal_transactions'], 3)
                self.assertTrue(data['dashboard']['is_difference_present'])

if __name__ == '__main__':
    unittest.main()

