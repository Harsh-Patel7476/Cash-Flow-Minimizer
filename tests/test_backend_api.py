import unittest
from app import app
from database.models import db, User, Group, Expense, Settlement, to_cents

class TestBackendAPI(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_01_groups_and_balances(self):
        res = self.client.get('/api/groups')
        self.assertEqual(res.status_code, 200)
        groups = res.json.get('groups', [])
        self.assertGreater(len(groups), 0)

        group_id = groups[0]['id']
        res_bal = self.client.get(f'/api/groups/{group_id}/balances')
        self.assertEqual(res_bal.status_code, 200)
        data = res_bal.json['data']
        self.assertTrue(data['is_balanced'], "Sum of net balances must be zero!")
        self.assertGreater(data['total_expenses'], 0)

    def test_02_all_three_algorithms_and_benchmark(self):
        res = self.client.get('/api/groups')
        group_id = res.json['groups'][0]['id']

        res_bench = self.client.get(f'/api/groups/{group_id}/benchmark')
        self.assertEqual(res_bench.status_code, 200)
        bench = res_bench.json['benchmark']
        self.assertEqual(len(bench['comparison']), 3)

        algos = {a['id']: a for a in bench['comparison']}
        self.assertIn('greedy_heap', algos)
        self.assertIn('ordered_multiset', algos)
        self.assertIn('exact_dp', algos)

        # All algorithms must find a valid plan
        for a_id in ['greedy_heap', 'ordered_multiset', 'exact_dp']:
            self.assertGreater(algos[a_id]['transactions_count'], 0)
            self.assertGreater(algos[a_id]['execution_time_us'], 0)

    def test_03_create_expense_multi_payer_and_split(self):
        res = self.client.get('/api/groups')
        group_id = res.json['groups'][0]['id']

        # Get group members
        res_members = self.client.get(f'/api/groups/{group_id}')
        members = res_members.json['members']
        self.assertGreaterEqual(len(members), 2)

        u1 = members[0]['user_id']
        u2 = members[1]['user_id']

        # Add a $60 expense paid by u1, split equally between u1 and u2 ($30 each)
        payload = {
            "title": "Kayak Rental Test",
            "amount": 60.00,
            "category": "Entertainment",
            "split_type": "equal",
            "payers": [{"user_id": u1, "amount": 60.00}],
            "splits": [{"user_id": u1}, {"user_id": u2}]
        }
        res_add = self.client.post(f'/api/groups/{group_id}/expenses', json=payload)
        self.assertEqual(res_add.status_code, 200)
        exp = res_add.json['expense']
        self.assertEqual(exp['amount'], 60.00)

        # Delete the test expense to keep database clean
        res_del = self.client.delete(f'/api/expenses/{exp["id"]}')
        self.assertEqual(res_del.status_code, 200)

    def test_04_record_settlement_and_balance_recalculation(self):
        res = self.client.get('/api/groups')
        group_id = res.json['groups'][0]['id']

        # Get balance before
        res_before = self.client.get(f'/api/groups/{group_id}/balances')
        bal_before = res_before.json['data']

        debtors = bal_before['debtors']
        creditors = bal_before['creditors']
        if debtors and creditors:
            d = debtors[0]
            c = creditors[0]
            pay_amt = 10.00

            # Record settlement
            res_rec = self.client.post(f'/api/groups/{group_id}/settlements/record', json={
                "payer_id": d["user_id"],
                "receiver_id": c["user_id"],
                "amount": pay_amt,
                "notes": "Test settlement transfer"
            })
            self.assertEqual(res_rec.status_code, 200)

            # Get balance after
            res_after = self.client.get(f'/api/groups/{group_id}/balances')
            bal_after = res_after.json['data']
            self.assertTrue(bal_after['is_balanced'])

    def test_05_analytics_and_export(self):
        res = self.client.get('/api/groups')
        group_id = res.json['groups'][0]['id']

        res_analytics = self.client.get(f'/api/groups/{group_id}/analytics')
        self.assertEqual(res_analytics.status_code, 200)
        self.assertIn('category_data', res_analytics.json)
        self.assertIn('monthly_data', res_analytics.json)

        res_csv = self.client.get(f'/api/groups/{group_id}/export-csv')
        self.assertEqual(res_csv.status_code, 200)
        self.assertEqual(res_csv.mimetype, 'text/csv')

        res_rep = self.client.get(f'/api/groups/{group_id}/export-report')
        self.assertEqual(res_rep.status_code, 200)
        self.assertIn('markdown', res_rep.json)

    def test_06_general_multi_user_group_invite_and_edit_expense(self):
        import uuid
        unique_email = f"tester-{uuid.uuid4().hex[:6]}@example.com"

        # 1. Register a brand-new user
        res_reg = self.client.post('/api/auth/register', json={
            "name": "Harsh Tester",
            "email": unique_email,
            "password": "secret123",
            "currency": "INR"
        })
        self.assertEqual(res_reg.status_code, 200)
        self.assertTrue(res_reg.json['success'])
        creator_id = res_reg.json['user']['id']

        # 2. Create a new INR group with custom new participant names
        res_grp = self.client.post('/api/groups', json={
            "name": "Manali Weekend",
            "category": "Trip",
            "currency": "INR",
            "new_member_names": ["Riya", "Kabir"]
        })
        self.assertEqual(res_grp.status_code, 200)
        grp = res_grp.json['group']
        self.assertEqual(grp['currency_code'], 'INR')
        self.assertTrue(grp['invite_code'].startswith('CFM-'))

        # 3. Quick-add another participant by name
        res_add_m = self.client.post(f'/api/groups/{grp["id"]}/members', json={"name": "Meera"})
        self.assertEqual(res_add_m.status_code, 200)
        meera_id = res_add_m.json['member']['user_id']

        # 4. Create an expense and then EDIT it
        res_exp = self.client.post(f'/api/groups/{grp["id"]}/expenses', json={
            "title": "Cab Booking",
            "amount": 1200.0,
            "category": "Transportation",
            "split_type": "equal",
            "payers": [{"user_id": creator_id, "amount": 1200.0}],
            "splits": [{"user_id": creator_id}, {"user_id": meera_id}]
        })
        self.assertEqual(res_exp.status_code, 200)
        exp_id = res_exp.json['expense']['id']

        # Trying to remove Meera while she owes ₹600 must fail (400)
        res_rem_fail = self.client.delete(f'/api/groups/{grp["id"]}/members/{meera_id}')
        self.assertEqual(res_rem_fail.status_code, 400)

        # Edit expense to ₹900
        res_edit = self.client.put(f'/api/expenses/{exp_id}', json={
            "title": "Cab Booking Updated",
            "amount": 900.0,
            "category": "Transportation",
            "split_type": "equal",
            "payers": [{"user_id": creator_id, "amount": 900.0}],
            "splits": [{"user_id": creator_id}, {"user_id": meera_id}]
        })
        self.assertEqual(res_edit.status_code, 200)
        self.assertEqual(res_edit.json['expense']['amount'], 900.0)

        # Verify updated balances (creator +450, Meera -450)
        res_bal = self.client.get(f'/api/groups/{grp["id"]}/balances')
        self.assertEqual(res_bal.status_code, 200)
        self.assertTrue(res_bal.json['data']['is_balanced'])
        meera_bal = next(m for m in res_bal.json['data']['member_balances'] if m['user_id'] == meera_id)
        self.assertEqual(meera_bal['net_balance'], -450.0)

        # Delete expense so Meera's balance returns to 0, then remove Meera
        self.client.delete(f'/api/expenses/{exp_id}')
        res_rem_ok = self.client.delete(f'/api/groups/{grp["id"]}/members/{meera_id}')
        self.assertEqual(res_rem_ok.status_code, 200)

        # Switch back to Alice and join group via invite_code
        self.client.post('/api/auth/switch-demo-user', json={"user_id": 1})
        res_join = self.client.post('/api/groups/join', json={"invite_code": grp['invite_code']})
        self.assertEqual(res_join.status_code, 200)

    def test_07_fresh_workspace_completely_new_people(self):
        # Create a brand-new workspace for a completely new group of friends
        res_create = self.client.post('/api/groups', json={
            "name": "Office Outing",
            "category": "Office",
            "currency": "INR",
            "creator_name": "Harsh",
            "fresh_workspace": True,
            "new_member_names": ["Meet, Yash, Dev"]
        })
        self.assertEqual(res_create.status_code, 200)
        grp = res_create.json['group']

        # GET /api/groups must return ONLY this group (no Goa Vacation Trip / demo groups)
        res_groups = self.client.get('/api/groups')
        self.assertEqual(res_groups.status_code, 200)
        self.assertEqual(len(res_groups.json['groups']), 1)
        self.assertEqual(res_groups.json['groups'][0]['id'], grp['id'])

        # Group members must be ONLY Harsh, Meet, Yash, Dev (no Alice/Bob/Charlie)
        res_detail = self.client.get(f'/api/groups/{grp["id"]}')
        self.assertEqual(res_detail.status_code, 200)
        names = {m['user_name'] for m in res_detail.json['members']}
        self.assertEqual(names, {"Harsh", "Meet", "Yash", "Dev"})

        # Clean up test group
        res_del = self.client.delete(f'/api/groups/{grp["id"]}')
        self.assertEqual(res_del.status_code, 200)

    def test_08_ai_copilot_live_context_answers(self):
        # Test Copilot reasoning against live seeded group data
        res_action = self.client.post('/api/groups/1/copilot', json={
            "question": "What am I supposed to do?"
        })
        self.assertEqual(res_action.status_code, 200)
        self.assertTrue(res_action.json['success'])
        self.assertTrue(len(res_action.json['reply']) > 20)
        self.assertIsInstance(res_action.json['actions'], list)

        res_algo = self.client.post('/api/groups/1/copilot', json={
            "question": "Compare Greedy vs Exact DP algorithms"
        })
        self.assertEqual(res_algo.status_code, 200)
        self.assertIn("Greedy", res_algo.json['reply'])
        self.assertIn("Exact", res_algo.json['reply'])

        res_spend = self.client.post('/api/groups/1/copilot', json={
            "question": "Where are we spending the most?"
        })
        self.assertEqual(res_spend.status_code, 200)
        self.assertTrue(res_spend.json['success'])
        self.assertTrue(len(res_spend.json['actions']) >= 1)


if __name__ == '__main__':
    unittest.main()

