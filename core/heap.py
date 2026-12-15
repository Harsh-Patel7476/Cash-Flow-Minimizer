"""
Binary Heap / Priority Queue implementation from scratch.
Provides explicit Max-Heap and Min-Heap structures with complete
bubble-up (sift-up) and bubble-down (sift-down) implementations.
Includes tree serialization for step-by-step visual inspection.
"""

from typing import List, Tuple, Optional, Any, Dict
from dataclasses import dataclass


@dataclass
class HeapNode:
    """A node inside the binary heap holding priority key and associated value."""
    key: int          # Priority metric (e.g., amount in integer cents)
    value: Any        # Associated payload (e.g., participant name)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "key": self.key,
            "value": self.value,
            "amount": round(self.key / 100.0, 2)
        }


class MaxHeap:
    """
    Max-Heap implementation using a dynamic array.
    Invariant: For every node i other than root, key(parent(i)) >= key(i).
    Root (index 0) always holds the maximum key.
    
    Time Complexities:
    - push: O(log N)
    - pop:  O(log N)
    - peek: O(1)
    - size: O(1)
    """

    def __init__(self):
        self._heap: List[HeapNode] = []

    def __len__(self) -> int:
        return len(self._heap)

    def is_empty(self) -> bool:
        return len(self._heap) == 0

    def peek(self) -> Optional[Tuple[int, Any]]:
        """Return the (key, value) of the maximum element without removing it."""
        if not self._heap:
            return None
        return self._heap[0].key, self._heap[0].value

    def push(self, key: int, value: Any) -> None:
        """
        Insert a new (key, value) pair into the heap.
        Step 1: Append node at the end of the array.
        Step 2: Sift up (bubble up) to restore the max-heap property.
        """
        node = HeapNode(key=key, value=value)
        self._heap.append(node)
        self._sift_up(len(self._heap) - 1)

    def pop(self) -> Optional[Tuple[int, Any]]:
        """
        Remove and return the maximum element (key, value) from the heap.
        Step 1: Swap root with the last element.
        Step 2: Remove the last element.
        Step 3: Sift down (bubble down) the new root to restore the max-heap property.
        """
        if not self._heap:
            return None
        if len(self._heap) == 1:
            root = self._heap.pop()
            return root.key, root.value

        root = self._heap[0]
        # Move last element to root and sift down
        self._heap[0] = self._heap.pop()
        self._sift_down(0)
        return root.key, root.value

    def _parent(self, i: int) -> int:
        return (i - 1) // 2

    def _left_child(self, i: int) -> int:
        return 2 * i + 1

    def _right_child(self, i: int) -> int:
        return 2 * i + 2

    def _sift_up(self, index: int) -> None:
        """
        Bubble up the element at index until the max-heap invariant is satisfied.
        Swaps with parent whenever child's key > parent's key.
        """
        curr = index
        while curr > 0:
            p = self._parent(curr)
            if self._heap[curr].key > self._heap[p].key:
                # Swap current and parent
                self._heap[curr], self._heap[p] = self._heap[p], self._heap[curr]
                curr = p
            else:
                break

    def _sift_down(self, index: int) -> None:
        """
        Bubble down the element at index until the max-heap invariant is satisfied.
        Finds the largest among index, left child, and right child, then swaps.
        """
        curr = index
        n = len(self._heap)

        while True:
            largest = curr
            left = self._left_child(curr)
            right = self._right_child(curr)

            if left < n and self._heap[left].key > self._heap[largest].key:
                largest = left

            if right < n and self._heap[right].key > self._heap[largest].key:
                largest = right

            if largest != curr:
                self._heap[curr], self._heap[largest] = self._heap[largest], self._heap[curr]
                curr = largest
            else:
                break

    def to_list(self) -> List[Dict[str, Any]]:
        """Return the array representation of the heap with index annotations."""
        return [
            {
                "index": i,
                "key": node.key,
                "amount": round(node.key / 100.0, 2),
                "name": str(node.value)
            }
            for i, node in enumerate(self._heap)
        ]

    def to_tree_dict(self) -> Optional[Dict[str, Any]]:
        """
        Convert heap array to a nested tree dictionary suitable for
        hierarchical visualization (D3 / SVG tree).
        """
        if not self._heap:
            return None

        def _build_node(i: int) -> Optional[Dict[str, Any]]:
            if i >= len(self._heap):
                return None
            node = self._heap[i]
            left = _build_node(self._left_child(i))
            right = _build_node(self._right_child(i))
            children = []
            if left:
                children.append(left)
            if right:
                children.append(right)
            return {
                "name": str(node.value),
                "key": node.key,
                "amount": round(node.key / 100.0, 2),
                "index": i,
                "children": children
            }

        return _build_node(0)

