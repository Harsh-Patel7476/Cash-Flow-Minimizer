import unittest
from core.heap import MaxHeap

class TestMaxHeap(unittest.TestCase):
    def setUp(self):
        self.heap = MaxHeap()

    def test_empty_heap(self):
        self.assertTrue(self.heap.is_empty())
        self.assertEqual(len(self.heap), 0)
        self.assertIsNone(self.heap.peek())
        self.assertIsNone(self.heap.pop())

    def test_push_and_peek(self):
        self.heap.push(100, "Alice")
        self.assertEqual(self.heap.peek(), (100, "Alice"))
        self.heap.push(500, "Bob")
        self.assertEqual(self.heap.peek(), (500, "Bob"))
        self.heap.push(300, "Charlie")
        self.assertEqual(self.heap.peek(), (500, "Bob"))
        self.assertEqual(len(self.heap), 3)

    def test_pop_ordering(self):
        items = [(10, "A"), (50, "B"), (30, "C"), (90, "D"), (20, "E"), (70, "F")]
        for k, v in items:
            self.heap.push(k, v)

        popped = []
        while not self.heap.is_empty():
            popped.append(self.heap.pop())

        keys = [k for k, v in popped]
        # Should be strictly non-increasing (max-first)
        self.assertEqual(keys, [90, 70, 50, 30, 20, 10])

    def test_duplicate_keys(self):
        self.heap.push(50, "Alice")
        self.heap.push(50, "Bob")
        self.heap.push(50, "Charlie")
        self.assertEqual(len(self.heap), 3)
        p1 = self.heap.pop()
        p2 = self.heap.pop()
        p3 = self.heap.pop()
        self.assertEqual(p1[0], 50)
        self.assertEqual(p2[0], 50)
        self.assertEqual(p3[0], 50)
        self.assertTrue(self.heap.is_empty())

    def test_to_list_and_tree(self):
        self.heap.push(40, "D")
        self.heap.push(10, "A")
        self.heap.push(30, "C")
        self.heap.push(20, "B")
        arr = self.heap.to_list()
        self.assertEqual(len(arr), 4)
        self.assertEqual(arr[0]["key"], 40)

        tree = self.heap.to_tree_dict()
        self.assertIsNotNone(tree)
        self.assertEqual(tree["key"], 40)
        self.assertTrue(len(tree["children"]) > 0)

if __name__ == '__main__':
    unittest.main()

