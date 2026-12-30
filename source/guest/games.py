"""Tiny offline arcade games; game state is independent of the display."""
import random

class Courier:
    """Collect parcels without hitting walls or your growing cable."""
    W, H = 18, 13
    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        self.body = [(8,6),(7,6),(6,6)]
        self.direction = self.pending = (1,0)
        self.score = 0
        self.over = False
        self.parcel = self.spawn()
    def spawn(self):
        spaces = [(x,y) for y in range(self.H) for x in range(self.W) if (x,y) not in self.body]
        return self.rng.choice(spaces) if spaces else None
    def steer(self, dx, dy):
        if (dx,dy) in ((0,1),(0,-1),(1,0),(-1,0)) and (dx,dy) != tuple(-v for v in self.direction):
            self.pending = (dx,dy)
    def tick(self):
        if self.over:
            return
        self.direction = self.pending
        x,y = self.body[0]
        dx,dy = self.direction
        head = x+dx,y+dy
        grow = head == self.parcel
        if not (0 <= head[0] < self.W and 0 <= head[1] < self.H) or head in (self.body if grow else self.body[:-1]):
            self.over = True
            return
        self.body.insert(0,head)
        if grow:
            self.score += 1
            self.parcel = self.spawn()
            self.over = self.parcel is None
        else:
            self.body.pop()

class Pulse:
    """Tap the lit panel before the clock runs out."""
    def __init__(self, rng=None, seconds=30):
        self.rng = rng or random.Random()
        self.left = seconds
        self.score = 0
        self.target = self.rng.randrange(9)
    def tap(self, index):
        if self.left <= 0:
            return
        if index == self.target:
            self.score += 1
            self.target = self.rng.choice([n for n in range(9) if n != self.target])
        else:
            self.score = max(0,self.score-1)
    def tick(self):
        self.left = max(0,self.left-1)
