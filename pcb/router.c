/* The search loop of pcb/router.py: A* over two layers of a grid.
 * mask: 1 where a track may not go, [layer][x][y]. via: 1 where a via may not go, [x][y].
 * src, dst: cell numbers. Writes the path, target first, and returns its length (0 = none). */
#include <math.h>
#include <stdlib.h>
#include <string.h>

typedef struct { float f, c; int s; } Item;
static Item *heap; static int size, room;
static void push(Item x) {
  if (size == room) heap = realloc(heap, (room = room ? 2 * room : 1 << 16) * sizeof *heap);
  int i = size++;
  while (i && heap[(i - 1) / 2].f > x.f) { heap[i] = heap[(i - 1) / 2]; i = (i - 1) / 2; }
  heap[i] = x;
}
static Item pop(void) {
  Item top = heap[0], x = heap[--size]; int i = 0;
  for (;;) {
    int k = 2 * i + 1;
    if (k >= size) break;
    if (k + 1 < size && heap[k + 1].f < heap[k].f) k++;
    if (heap[k].f >= x.f) break;
    heap[i] = heap[k]; i = k;
  }
  heap[i] = x;
  return top;
}

int find_path(int nx, int ny, const unsigned char *mask, const unsigned char *via, float via_cost,
              const int *src, int ns, const int *dst, int nd, int *out, int max) {
  int n = nx * ny, len = 0, box[4] = { nx, 0, ny, 0 };
  float *best = malloc(2 * n * sizeof *best); int *prev = malloc(2 * n * sizeof *prev);
  unsigned char *goal = calloc(2 * n, 1);
  for (int i = 0; i < 2 * n; i++) { best[i] = 1e18f; prev[i] = -1; }
  for (int i = 0; i < nd; i++) {
    int x = dst[i] % n / ny, y = dst[i] % n % ny; goal[dst[i]] = 1;
    if (x < box[0]) box[0] = x;
    if (x > box[1]) box[1] = x;
    if (y < box[2]) box[2] = y;
    if (y > box[3]) box[3] = y;
  }
#define H(x, y) ({ float a_ = (x) < box[0] ? box[0] - (x) : (x) > box[1] ? (x) - box[1] : 0; \
    float b_ = (y) < box[2] ? box[2] - (y) : (y) > box[3] ? (y) - box[3] : 0; \
    a_ > b_ ? a_ + .414f * b_ : b_ + .414f * a_; })
  size = 0;
  for (int i = 0; i < ns; i++) { int s = src[i]; best[s] = 0; push((Item){ H(s % n / ny, s % n % ny), 0, s }); }
  static const int DX[8] = { 1, -1, 0, 0, 1, 1, -1, -1 }, DY[8] = { 0, 0, 1, -1, 1, -1, 1, -1 };
  while (size) {
    Item it = pop(); int s = it.s;
    if (it.c > best[s] + 1e-4f) continue;
    if (goal[s]) { for (; s >= 0 && len < max; s = prev[s]) out[len++] = s; break; }
    int k = s / n, x = s % n / ny, y = s % n % ny, p = prev[s], px = 9, py = 9;
    if (p >= 0) { px = x - p % n / ny; py = y - p % n % ny; }
    for (int d = 0; d < 9; d++) {
      int a, b, t; float c;
      if (d == 8) { if (via[x * ny + y]) continue; a = x; b = y; t = s < n ? s + n : s - n; c = it.c + via_cost; }
      else {
        a = x + DX[d]; b = y + DY[d];
        if (a < 0 || b < 0 || a >= nx || b >= ny) continue;
        t = k * n + a * ny + b;
        if (mask[t] && !goal[t]) continue;
        c = it.c + (d < 4 ? 1 : 1.42f) + (p >= 0 && (px != DX[d] || py != DY[d]) ? .3f : 0);
      }
      if (c < best[t] - 1e-4f) { best[t] = c; prev[t] = s; push((Item){ c + H(a, b), c, t }); }
    }
  }
  free(best); free(prev); free(goal);
  return len;
}
