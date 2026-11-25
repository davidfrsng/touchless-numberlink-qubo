import TouchlessNP.Lemmas

/-!
# Lemma 5 (local solutions): the checker

A tile configuration is given by the ports used by the through colour `X` (two ports for a
free tile, one port for a terminal tile whose centre is the terminal of `X`). Colour codes in
a tile: filler `j ↦ j` (0..15), `X ↦ 16`, wall pair `j ↦ 17 + j`.
-/

namespace TouchlessNumberlink

/-- The four sides of a tile. -/
inductive Dir
  | E | S | W | N
  deriving DecidableEq, Repr

/-- Port cell of a side (local coordinates). -/
def Dir.port : Dir → Cell
  | .E => (12, 6)
  | .S => (6, 12)
  | .W => (0, 6)
  | .N => (6, 0)

/-- Colour code of a wall cell: `17 + j` for wall pair `j`, `100` for non-wall cells. -/
def wallCode (w : Cell) : ℕ :=
  match wallPairs.findIdx? (fun p => p.1 == w || p.2 == w) with
  | some j => 17 + j
  | none => 100

/-- Local colouring: region cells from the table `s`, wall cells their wall colour. -/
def lcol (s : List (Cell × ℕ)) (w : Cell) : ℕ :=
  match s.lookup w with
  | some q => q
  | none => wallCode w

/-- All 169 cells of a tile. -/
def allLocal : List Cell :=
  (List.range 13).flatMap fun y => (List.range 13).map fun x => (x, y)

/-- Neighbours of a local cell inside the tile. -/
def localNbrs (w : Cell) : List Cell :=
  ([(w.1 + 1, w.2), (w.1, w.2 + 1)] ++ (if 0 < w.1 then [(w.1 - 1, w.2)] else []) ++
    (if 0 < w.2 then [(w.1, w.2 - 1)] else [])).filter fun u => u.1 < 13 && u.2 < 13

/-- Required number of equally coloured neighbours inside the tile: 1 for terminals (fillers,
walls, the centre of a terminal tile) and for the used ports, 2 otherwise. -/
def reqLocal (s : List (Cell × ℕ)) (dirs : List Dir) (term : Bool) (w : Cell) : ℕ :=
  if localTerms.contains w then 1
  else if lcol s w == 16 && ((term && w == center) || (dirs.map Dir.port).contains w) then 1
  else 2

/-- Boolean adjacency. -/
def adjB (u v : Cell) : Bool := decide (Adj u v)

/-- All conditions of Lemma 5 for one configuration. `paths` lists every colour class
0..16 as an ordered path (certificate for connectivity). -/
def checkConfig (s : List (Cell × ℕ)) (paths : List (List Cell)) (dirs : List Dir)
    (term : Bool) : Bool :=
  -- the table colours region cells only, with codes 0..16
  s.all (fun e => allLocal.contains e.1 && !wallCells.contains e.1 && e.2 ≤ 16) &&
  -- every cell of the tile is coloured
  allLocal.all (fun w => lcol s w != 100) &&
  -- on the border of the tile, `X` occurs only on ports
  allLocal.all (fun w => !(w.1 == 0 || w.1 == 12 || w.2 == 0 || w.2 == 12) || lcol s w != 16 ||
    [(12, 6), (6, 12), (0, 6), (6, 0)].contains w) &&
  -- (G1) inside the tile
  allLocal.all (fun w =>
    ((localNbrs w).filter fun u => lcol s u == lcol s w).length == reqLocal s dirs term w) &&
  -- exactly the ports in `dirs` carry `X`
  [Dir.E, Dir.S, Dir.W, Dir.N].all (fun d => (lcol s d.port == 16) == dirs.contains d) &&
  -- filler terminals carry their colour, the centre carries `X`
  (List.range 16).all (fun j => match fillPairs[j]? with
    | some p => lcol s p.1 == j && lcol s p.2 == j
    | none => false) &&
  lcol s center == 16 &&
  -- every colour class 0..16 is the path given in `paths`
  paths.length == 17 &&
  (List.range 17).all (fun q => match paths[q]? with
    | some p => (p.zip p.tail).all (fun e => adjB e.1 e.2) && decide p.Nodup &&
        p.all (fun w => lcol s w == q && allLocal.contains w) &&
        (allLocal.filter fun w => lcol s w == q).length == p.length
    | none => false)

end TouchlessNumberlink
