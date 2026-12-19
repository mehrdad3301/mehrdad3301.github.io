---
title: Solving Advent of Code Day 12  
date: 2026-12-19
description: walking through solving the last day's challenge step-by-step  
image: assets/og-aoc-day-12.png
---
### Intro 
[Advent of Code](https://adventofcode.com/) (AoC) is a yearly series of programming puzzles that runs through December like an [advent calendar](https://en.wikipedia.org/wiki/Advent_calendar). To me, they are different from the problems you see in programming competitions like ICPC. Contest problems ask for an algorithm that is provably efficient for every valid input. AoC gives you one carefully designed input file, and asks for one answer. The puzzles are heavier on implementation, and the trick is often less about finding the asymptotically optimal algorithm than about spotting the structure hidden in that specific input. 

The last time I took part was 2022. This year a few of my colleagues were excited about the challenges, and I decided to join them. This blog post is about my approach to solving [day 12's puzzle](https://adventofcode.com/2026/day/12), which was the last one in 2026. 

### Problem statement 
The puzzle gives us a few small rules for building a huge grid, and asks for the shortest path across it. Each room in the input is identified by a character and comes with two blueprints. Consider the following input:  

```
Room: "9" 

29
29 

..
#.

Room: "2" 

92 
29 

.#
.#
```

The second blueprint, the tile, is what the grid for a character looks like, where . is a free cell and # is a wall. However, before we use the tile to generate the grid, we can expand each character recursively with the first blueprint, an arbitrary number of times. For instance, for the character '2', if we expand it once with the first blueprint, and then replace each character with its second blueprint, we reach the following grid: 

```
...#
#..#
.#..
.##.
```

If we expand it twice with the first blueprint, we reach the following grid: 

```
.#.....#
.##.#..#
.#...#..
.##..##.
...#.#..
#..#.##.
.#...#..
.##..##.
```

<img class="plan wide" src="assets/aoc-expansion.svg" alt="Room 2 expanded step by step: the single character 2 becomes the 2 by 2 grid 92/29, then a 4 by 4 grid of characters, and finally each character is swapped for its 2 by 2 tile, giving the 8 by 8 grid of free cells and walls">

Given the rooms and their blueprints, find the shortest path, moving up, down, left or right through free cells, from the leftmost column to the rightmost column of the grid generated from a given character and expanded recursively 8 times. 

### Naive ideas and why they fail 
At first look, this is just a shortest path problem, that we can solve by a simple Dijkstra. But it's much more complicated than that. For starters, we can't materialize the grid into memory! For each recursion, the search space grows exponentially. At 8 levels deep, for blueprints of size 19 × 19, which is what the input puzzle uses (the example above uses 2 × 2), the fully constructed grid is 19^9 ≈ 3.2 × 10^11 cells wide and just as tall, which is (19^9)^2 ≈ 10^23 cells in total. Even with a single bit per cell, that's roughly 13 zettabytes! 

<img class="plan wide" src="assets/aoc-naive-memory.svg" alt="Bar chart on a log scale of the memory needed to store the fully expanded grid at one bit per cell, for 0 to 8 expansions. Up to 3 expansions fit under a 16 GB laptop RAM line, peaking at 2.1 GB; 4 expansions already need 766 GB, and 8 expansions, the puzzle's grid, need 13 zettabytes">

So the grid size for the input puzzle is huge. Even if we modify Dijkstra so that it lazily loads each tile into memory only when it needs it, the search space is huge and it would take roughly 10^14 seconds, which is about 3 million years, even if we visit a billion cells per second. 

### Leveraging the repeating hierarchical structure 

We can derive some intuition from the failed solutions so far. If you look more closely, the grid is made of relatively simple blueprints and that means the final grid is largely made up of repeated sub-grids. Same thing is true for each level of the grid. So what if we remembered every shortest path from each border to every other border for every character/room at each level?! By border cells, I mean the free cells on the edge of a room, which are the only places a path can enter or leave it. This works because a shortest path that crosses a room only cares about where it enters and where it leaves; what happens inside doesn't matter to the rest of the path. The second time we enter room "2" at level 5, we already know how to get out, without going down the hierarchical structure. And there isn't much to remember: my input has 36 rooms, so each level has at most 36 different blocks to solve, and each one is solved once and reused everywhere it repeats. Let's look at what this looks like for a contrived example: 

<div class="scrolly">
  <figure class="scrolly-figure">
    <img class="is-active" data-step="1" src="assets/aoc-zoom-1.svg" alt="Two tilted planes. Below: the cells of one 4 by 4 block of room 2, with a node in every free cell and edges between neighbours. Above: the same block with only its boundary cells, joined by edges labelled with Dijkstra's shortest distances between them.">
    <img data-step="2" src="assets/aoc-zoom-2.svg" alt="Below: the level-1 block and its distances. Above: the level-2 block made of four level-1 blocks, each with its own distance edges, and red edges for single steps across the borders between them. The level-1 block is the dashed top-right quarter.">
    <img data-step="3" src="assets/aoc-zoom-3.svg" alt="Below: the level-2 graph. Above: the level-3 block made of four level-2 blocks, with their distance edges and red steps across borders.">
    <img data-step="4" src="assets/aoc-zoom-4.svg" alt="Below: the level-3 graph. Above: the whole 32 by 32 level-4 grid, made of four level-3 blocks, with the shortest route from the left column to the right column in blue: 87 steps.">
  </figure>
  <div class="scrolly-steps">
    <div class="scrolly-step" data-step="1">
      <p><strong>Level 1.</strong> Start with the smallest block: one room, expanded once, 4 × 4 cells. Run Dijkstra on its cells from every free cell on its border, and keep only the distances between border cells.</p>
    </div>
    <div class="scrolly-step" data-step="2">
      <p><strong>Level 2.</strong> A level-2 block is four level-1 blocks. Its graph has their border cells as nodes, their remembered distances as edges, and a one-step edge (red) wherever two blocks touch. Dijkstra on this small graph gives the distances between the border cells of the level-2 block.</p>
    </div>
    <div class="scrolly-step" data-step="3">
      <p><strong>Level 3.</strong> The same again, one level up. The level-2 block below is the dashed quarter of the level-3 block; we never look at its cells again.</p>
    </div>
    <div class="scrolly-step" data-step="4">
      <p><strong>Level 4.</strong> At the top, connect the left column to the right column and run Dijkstra once more. The route (blue) is 87 steps, the same answer Dijkstra gives on all 32 × 32 cells.</p>
    </div>
  </div>
</div>

<script>
(() => {
  const box = document.querySelector(".scrolly");
  if (!box || !("IntersectionObserver" in window)) return;
  const imgs = box.querySelectorAll(".scrolly-figure img");
  const steps = box.querySelectorAll(".scrolly-step");
  const show = (n) => {
    imgs.forEach((img) => img.classList.toggle("is-active", img.dataset.step === n));
    steps.forEach((s) => s.classList.toggle("is-active", s.dataset.step === n));
  };
  const io = new IntersectionObserver((entries) => {
    entries.forEach((e) => { if (e.isIntersecting) show(e.target.dataset.step); });
  }, { rootMargin: "-45% 0px -45% 0px" });
  steps.forEach((s) => io.observe(s));
  box.classList.add("is-ready");
  show("1");
})();
</script>

So our algorithm is as follows: 

- at the lowest level, run Dijkstra on the cells of each room's tile from every border cell, and remember the distances between its border cells
- at the next level, build a graph from the border cells of the blocks below, and connect them using a one-step edge wherever two blocks touch
- run Dijkstra on this graph from every border cell, and remember the distances between the border cells of the new block
- repeat until we reach the top level, where the answer is the shortest distance from a border cell on the leftmost column to one on the rightmost column

### Deadly mistake that burned
When connecting the graph at a lower level to construct the new graph, I kept all the points on their borders even though they might not be reachable. After I constructed the new graph, I had to run Dijkstra from each point to get all-pairs shortest paths. The problem is that the border of a block gets 19 times longer at each level, so if we keep every border cell, the number of points grows 19 times at each level too: 76 points at level 1, 1,444 at level 2, 27,436 at level 3, and 521,284 at level 4, and tens of billions per block near the top. 

But we shouldn't carry a point to a higher level if it is fully isolated, meaning it can't reach any other border cell of its block. A path that enters such a cell has nowhere to go but back out the way it came, so it can never be part of a shortest path. It turns out most border cells are like that: once I dropped them, no block in my input kept more than 4 border points, at any level. I just had to add [one line](https://github.com/mehrdad3301/Advent-of-Code/blob/master/2026/12/12.py#L139) to my solution for it to work for 8 levels deep, and the whole thing now runs in under a second. This small solution was not trivial to find in the beginning, but fortunately it made everything work at last. 

### Summary 
The idea of this puzzle was very intuitive, and it is similar to the algorithms that actually find shortest paths in [road networks](https://arxiv.org/pdf/1504.05140) in many ways. Arriving at it on my own, after many failed attempts, was the most satisfying part of the whole month, and that feeling is exactly why I do these puzzles. Even now that AI can easily solve these challenges, I think they are still fun to do without AI assistance, similar to chess. Solving algorithmic problems really helps my brain stay sharp, especially now that I delegate a lot of things to AI.  