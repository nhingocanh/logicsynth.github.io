-- Formalization of the one-coordinate Quine–McCluskey merge law
-- and the NAND/NOR functional-completeness identities.
def nand (x y : Bool) : Bool := !(x && y)
def nor (x y : Bool) : Bool := !(x || y)
theorem qmc_merge (x p : Bool) :
    ((x && p) || (!x && p)) = p := by
  cases x <;> cases p <;> decide
theorem nand_not (a : Bool) : nand a a = !a := by
  cases a <;> decide
theorem nand_and (a b : Bool) : nand (nand a b) (nand a b) = (a && b) := by
  cases a <;> cases b <;> decide
theorem nand_or (a b : Bool) : nand (nand a a) (nand b b) = (a || b) := by
  cases a <;> cases b <;> decide
theorem nor_not (a : Bool) : nor a a = !a := by
  cases a <;> decide
theorem nor_or (a b : Bool) : nor (nor a b) (nor a b) = (a || b) := by
  cases a <;> cases b <;> decide
theorem nor_and (a b : Bool) : nor (nor a a) (nor b b) = (a && b) := by
  cases a <;> cases b <;> decide
theorem nand_nand (a b c d : Bool) :
    nand (nand a b) (nand c d) = ((a && b) || (c && d)) := by
  cases a <;> cases b <;> cases c <;> cases d <;> decide
theorem nor_nor (a b c d : Bool) :
    nor (nor a b) (nor c d) = ((a || b) && (c || d)) := by
  cases a <;> cases b <;> cases c <;> cases d <;> decide

namespace QM
abbrev Cube (n : Nat) := Fin n → Option Bool
abbrev Assignment (n : Nat) := Fin n → Bool
variable {n : Nat}
def Covers (p : Cube n) (x : Assignment n) : Prop :=
  ∀ j b, p j = some b → x j = b

def fixBit (p : Cube n) (i : Fin n) (b : Bool) : Cube n :=
  fun j => if j = i then some b else p j

def Valid (p : Cube n) (allowed : Assignment n → Prop) : Prop :=
  ∀ x, Covers p x → allowed x

theorem child_iff (p : Cube n) (i : Fin n) (h : p i = none)
    (x : Assignment n) (b : Bool) :
    Covers (fixBit p i b) x ↔ Covers p x ∧ x i = b := by
  constructor
  · intro hc
    constructor
    · intro j v hj
      by_cases e : j = i
      · subst j
        simp [h] at hj
      · exact hc j v (by simp [fixBit, e, hj])
    · exact hc i b (by simp [fixBit])
  · rintro ⟨hp, hi⟩ j v hj
    by_cases e : j = i
    · subst j
      simp [fixBit] at hj
      exact hi.trans hj
    · exact hp j v (by simpa [fixBit, e] using hj)

theorem merge_exact (p : Cube n) (i : Fin n) (h : p i = none)
    (x : Assignment n) :
    Covers p x ↔ Covers (fixBit p i false) x ∨ Covers (fixBit p i true) x := by
  rw [child_iff p i h, child_iff p i h]
  cases x i <;> simp

theorem merge_valid (p : Cube n) (i : Fin n) (h : p i = none)
    (allowed : Assignment n → Prop)
    (left : Valid (fixBit p i false) allowed)
    (right : Valid (fixBit p i true) allowed) : Valid p allowed := by
  intro x hx
  cases (merge_exact p i h x).mp hx with
  | inl hl => exact left x hl
  | inr hr => exact right x hr
#print axioms merge_exact
#print axioms merge_valid
end QM

/-!
# LogicSynth – hình thức hóa các định lý then chốt của Đề tài 35 (yêu cầu M6)

Viết cho Lean 4 core (không cần Mathlib), theo Phụ lục B của giáo trình.
Không còn chỗ chứng minh bỏ trống; CI chạy `lake build` để kiểm tra tự động (yêu cầu R9).

Nội dung:
1. Hệ {NAND} và hệ {NOR} là đầy đủ (Định lý 6.2e, 6.2f) – phép dịch mọi biểu
   thức {¬, ∧, ∨, hằng} sang biểu thức chỉ dùng NAND (hoặc chỉ NOR) bảo toàn giá trị.
2. Tính đúng của phép biến đổi AND–OR → NAND–NAND (mục T4 của đề tài).
3. Bổ đề gộp của Quine–McCluskey: x·K ∨ x̄·K = K, nên gộp hai implicant
   khác nhau đúng một biến cho một implicant (cơ sở của giai đoạn 1).
4. Định lý 6.5: mọi dạng tuyển chuẩn tắc tối thiểu (theo số từ tố) chỉ gồm
   implicant nguyên tố – phát biểu và chứng minh đầy đủ, không giả thiết thêm.
-/

namespace LogicSynth

/-- Phép gán giá trị: biến được đánh số bằng số tự nhiên. -/
abbrev Env := Nat → Bool

/-! ## 1. Hệ {NAND}, {NOR} đầy đủ -/

/-- Biểu thức trên hệ {¬, ∧, ∨} và hằng. -/
inductive BExpr where
  | var   : Nat → BExpr
  | const : Bool → BExpr
  | not   : BExpr → BExpr
  | and   : BExpr → BExpr → BExpr
  | or    : BExpr → BExpr → BExpr
  deriving Repr

def BExpr.eval (env : Env) : BExpr → Bool
  | .var i   => env i
  | .const b => b
  | .not e   => !(e.eval env)
  | .and a b => a.eval env && b.eval env
  | .or a b  => a.eval env || b.eval env

/-- Biểu thức chỉ dùng cổng NAND (không có hằng: hằng được dựng từ biến 0). -/
inductive NandExpr where
  | var  : Nat → NandExpr
  | nand : NandExpr → NandExpr → NandExpr
  deriving Repr

def NandExpr.eval (env : Env) : NandExpr → Bool
  | .var i    => env i
  | .nand a b => !(a.eval env && b.eval env)

namespace NandExpr
/-- x̄ = x ↑ x -/
def neg (a : NandExpr) : NandExpr := nand a a
/-- 1 = x ↑ (x ↑ x) -/
def tt : NandExpr := nand (var 0) (neg (var 0))
/-- 0 = 1̄ -/
def ff : NandExpr := neg tt

theorem eval_neg (env : Env) (a : NandExpr) : (neg a).eval env = !(a.eval env) := by
  show (!(a.eval env && a.eval env)) = !(a.eval env)
  generalize a.eval env = x
  cases x <;> rfl

theorem eval_nand (env : Env) (a b : NandExpr) :
    (nand a b).eval env = !(a.eval env && b.eval env) := rfl
end NandExpr

/-- Phép dịch sang hệ {NAND} theo chứng minh Định lý 6.2e. -/
def toNand : BExpr → NandExpr
  | .var i       => .var i
  | .const true  => NandExpr.tt
  | .const false => NandExpr.ff
  | .not e       => NandExpr.neg (toNand e)
  | .and a b     => NandExpr.neg (.nand (toNand a) (toNand b))
  | .or a b      => .nand (NandExpr.neg (toNand a)) (NandExpr.neg (toNand b))

/-- **Định lý 6.2e (hình thức hóa).** Phép dịch bảo toàn giá trị tại mọi phép gán,
nên mọi hàm Boole biểu diễn được chỉ bằng NAND. -/
theorem toNand_correct (env : Env) : ∀ e : BExpr, (toNand e).eval env = e.eval env
  | .var _ => rfl
  | .const true => by
      show (!(env 0 && !(env 0 && env 0))) = true
      generalize env 0 = x
      cases x <;> rfl
  | .const false => by
      show (!((!(env 0 && !(env 0 && env 0))) && (!(env 0 && !(env 0 && env 0))))) = false
      generalize env 0 = x
      cases x <;> rfl
  | .not e => by
      show (NandExpr.neg (toNand e)).eval env = !(e.eval env)
      rw [NandExpr.eval_neg, toNand_correct env e]
  | .and a b => by
      show (NandExpr.neg (.nand (toNand a) (toNand b))).eval env = (a.eval env && b.eval env)
      rw [NandExpr.eval_neg, NandExpr.eval_nand, toNand_correct env a, toNand_correct env b]
      generalize a.eval env = x
      generalize b.eval env = y
      cases x <;> cases y <;> rfl
  | .or a b => by
      show (NandExpr.nand (NandExpr.neg (toNand a)) (NandExpr.neg (toNand b))).eval env
        = (a.eval env || b.eval env)
      rw [NandExpr.eval_nand, NandExpr.eval_neg, NandExpr.eval_neg,
        toNand_correct env a, toNand_correct env b]
      generalize a.eval env = x
      generalize b.eval env = y
      cases x <;> cases y <;> rfl

/-- Biểu thức chỉ dùng cổng NOR. -/
inductive NorExpr where
  | var : Nat → NorExpr
  | nor : NorExpr → NorExpr → NorExpr
  deriving Repr

def NorExpr.eval (env : Env) : NorExpr → Bool
  | .var i   => env i
  | .nor a b => !(a.eval env || b.eval env)

namespace NorExpr
def neg (a : NorExpr) : NorExpr := nor a a
/-- 0 = x ↓ (x ↓ x) -/
def ff : NorExpr := nor (var 0) (neg (var 0))
def tt : NorExpr := neg ff

theorem eval_neg (env : Env) (a : NorExpr) : (neg a).eval env = !(a.eval env) := by
  show (!(a.eval env || a.eval env)) = !(a.eval env)
  generalize a.eval env = x
  cases x <;> rfl

theorem eval_nor (env : Env) (a b : NorExpr) :
    (nor a b).eval env = !(a.eval env || b.eval env) := rfl
end NorExpr

/-- Phép dịch đối ngẫu sang hệ {NOR} (Định lý 6.2f). -/
def toNor : BExpr → NorExpr
  | .var i       => .var i
  | .const true  => NorExpr.tt
  | .const false => NorExpr.ff
  | .not e       => NorExpr.neg (toNor e)
  | .and a b     => .nor (NorExpr.neg (toNor a)) (NorExpr.neg (toNor b))
  | .or a b      => NorExpr.neg (.nor (toNor a) (toNor b))

/-- **Định lý 6.2f (hình thức hóa).** -/
theorem toNor_correct (env : Env) : ∀ e : BExpr, (toNor e).eval env = e.eval env
  | .var _ => rfl
  | .const true => by
      show (!((!(env 0 || !(env 0 || env 0))) || (!(env 0 || !(env 0 || env 0))))) = true
      generalize env 0 = x
      cases x <;> rfl
  | .const false => by
      show (!(env 0 || !(env 0 || env 0))) = false
      generalize env 0 = x
      cases x <;> rfl
  | .not e => by
      show (NorExpr.neg (toNor e)).eval env = !(e.eval env)
      rw [NorExpr.eval_neg, toNor_correct env e]
  | .and a b => by
      show (NorExpr.nor (NorExpr.neg (toNor a)) (NorExpr.neg (toNor b))).eval env
        = (a.eval env && b.eval env)
      rw [NorExpr.eval_nor, NorExpr.eval_neg, NorExpr.eval_neg,
        toNor_correct env a, toNor_correct env b]
      generalize a.eval env = x
      generalize b.eval env = y
      cases x <;> cases y <;> rfl
  | .or a b => by
      show (NorExpr.neg (.nor (toNor a) (toNor b))).eval env = (a.eval env || b.eval env)
      rw [NorExpr.eval_neg, NorExpr.eval_nor, toNor_correct env a, toNor_correct env b]
      generalize a.eval env = x
      generalize b.eval env = y
      cases x <;> cases y <;> rfl

/-! ## 2. Dạng tuyển chuẩn tắc và phép biến đổi AND–OR → NAND–NAND -/

/-- Từ tố: (chỉ số biến, cực tính); cực tính `true` là x, `false` là x̄. -/
abbrev Lit := Nat × Bool
/-- Hội sơ cấp (cube). -/
abbrev Term := List Lit
/-- Dạng tuyển chuẩn tắc (SOP). -/
abbrev Sop := List Term

def litVal (env : Env) : Lit → Bool
  | (i, true)  => env i
  | (i, false) => !(env i)

def termVal (env : Env) : Term → Bool
  | []     => true
  | l :: t => litVal env l && termVal env t

def sopVal (env : Env) : Sop → Bool
  | []     => false
  | t :: d => termVal env t || sopVal env d

/-- AND nhiều đầu vào trên danh sách tín hiệu. -/
def allB : List Bool → Bool
  | []      => true
  | b :: bs => b && allB bs

/-- Cổng NAND nhiều đầu vào. -/
def nandN (bs : List Bool) : Bool := !(allB bs)

def litVals (env : Env) : Term → List Bool
  | []     => []
  | l :: t => litVal env l :: litVals env t

/-- Tầng 1: mỗi hội sơ cấp thành một cổng NAND. -/
def level1 (env : Env) : Sop → List Bool
  | []     => []
  | t :: d => nandN (litVals env t) :: level1 env d

/-- Tầng 2: một cổng NAND gom đầu ra tầng 1. -/
def nandNand (env : Env) (d : Sop) : Bool := nandN (level1 env d)

theorem allB_litVals (env : Env) : ∀ t : Term, allB (litVals env t) = termVal env t
  | [] => rfl
  | l :: t => by
      show (litVal env l && allB (litVals env t)) = (litVal env l && termVal env t)
      rw [allB_litVals env t]

/-- **Tính đúng của AND–OR → NAND–NAND**: mạch hai tầng NAND tính đúng hàm
của dạng tuyển chuẩn tắc, tại mọi phép gán (quy nạp theo số hội sơ cấp). -/
theorem nandNand_correct (env : Env) : ∀ d : Sop, nandNand env d = sopVal env d
  | [] => rfl
  | t :: d => by
      have ih := nandNand_correct env d
      show (!(allB (nandN (litVals env t) :: level1 env d))) = (termVal env t || sopVal env d)
      rw [← ih]
      show (!((!(allB (litVals env t))) && allB (level1 env d)))
        = (termVal env t || !(allB (level1 env d)))
      rw [allB_litVals env t]
      generalize termVal env t = x
      generalize allB (level1 env d) = y
      cases x <;> cases y <;> rfl

/-! ## 3. Bổ đề gộp của Quine–McCluskey -/

/-- K là implicant của f: K = 1 ⇒ f = 1 (Định nghĩa 6.5). -/
def Implicant (f : Env → Bool) (t : Term) : Prop :=
  ∀ env, termVal env t = true → f env = true

/-- x·K ∨ x̄·K = K. -/
theorem merge_lemma (env : Env) (i : Nat) (t : Term) :
    (termVal env ((i, true) :: t) || termVal env ((i, false) :: t)) = termVal env t := by
  show ((env i && termVal env t) || (!(env i) && termVal env t)) = termVal env t
  generalize env i = x
  generalize termVal env t = y
  cases x <;> cases y <;> rfl

/-- Gộp hai implicant khác nhau đúng ở biến i cho một implicant (bước gộp QM đúng). -/
theorem merge_implicant (f : Env → Bool) (i : Nat) (t : Term)
    (h1 : Implicant f ((i, true) :: t)) (h0 : Implicant f ((i, false) :: t)) :
    Implicant f t := by
  intro env ht
  cases hx : env i
  · apply h0 env
    show (!(env i) && termVal env t) = true
    rw [hx, ht] <;> rfl
  · apply h1 env
    show (env i && termVal env t) = true
    rw [hx, ht] <;> rfl

/-! ## 4. Định lý 6.5: dạng tối thiểu chỉ gồm implicant nguyên tố -/

def lits : Term → Nat
  | []     => 0
  | _ :: t => lits t + 1

/-- Tổng số từ tố của một dạng tuyển chuẩn tắc. -/
def litCount : Sop → Nat
  | []     => 0
  | t :: d => lits t + litCount d

/-- D biểu diễn f. -/
def Represents (f : Env → Bool) (d : Sop) : Prop := ∀ env, sopVal env d = f env

/-- D là dạng tuyển chuẩn tắc tối thiểu của f theo số từ tố. -/
def Minimal (f : Env → Bool) (d : Sop) : Prop :=
  Represents f d ∧ ∀ d' : Sop, Represents f d' → litCount d ≤ litCount d'

theorem termVal_append (env : Env) :
    ∀ a b : Term, termVal env (a ++ b) = (termVal env a && termVal env b)
  | [], b => by
      show termVal env b = (true && termVal env b)
      generalize termVal env b = y
      cases y <;> rfl
  | l :: a, b => by
      show (litVal env l && termVal env (a ++ b)) = ((litVal env l && termVal env a) && termVal env b)
      rw [termVal_append env a b]
      generalize litVal env l = x
      generalize termVal env a = y
      generalize termVal env b = z
      cases x <;> cases y <;> cases z <;> rfl

theorem sopVal_append (env : Env) :
    ∀ a b : Sop, sopVal env (a ++ b) = (sopVal env a || sopVal env b)
  | [], b => by
      show sopVal env b = (false || sopVal env b)
      generalize sopVal env b = y
      cases y <;> rfl
  | t :: a, b => by
      show (termVal env t || sopVal env (a ++ b)) = ((termVal env t || sopVal env a) || sopVal env b)
      rw [sopVal_append env a b]
      generalize termVal env t = x
      generalize sopVal env a = y
      generalize sopVal env b = z
      cases x <;> cases y <;> cases z <;> rfl

theorem lits_append : ∀ a b : Term, lits (a ++ b) = lits a + lits b
  | [], b => by
      show lits b = 0 + lits b
      omega
  | _ :: a, b => by
      show lits (a ++ b) + 1 = (lits a + 1) + lits b
      rw [lits_append a b] <;> omega

theorem lits_cons (l : Lit) (t : Term) : lits (l :: t) = lits t + 1 := rfl

theorem litCount_append : ∀ a b : Sop, litCount (a ++ b) = litCount a + litCount b
  | [], b => by
      show litCount b = 0 + litCount b
      omega
  | t :: a, b => by
      show lits t + litCount (a ++ b) = (lits t + litCount a) + litCount b
      rw [litCount_append a b] <;> omega

theorem litCount_cons (t : Term) (d : Sop) : litCount (t :: d) = lits t + litCount d := rfl

/-- **Bước then chốt.** Nếu bỏ từ tố l khỏi hội sơ cấp t₁ ++ l :: t₂ mà phần còn lại
vẫn là implicant của f, thì dạng mới vẫn biểu diễn f và có ít từ tố hơn ngặt. -/
theorem drop_literal (f : Env → Bool) (pre post : Sop) (t1 t2 : Term) (l : Lit)
    (hD : Represents f (pre ++ (t1 ++ l :: t2) :: post))
    (hK : Implicant f (t1 ++ t2)) :
    Represents f (pre ++ (t1 ++ t2) :: post) ∧
      litCount (pre ++ (t1 ++ t2) :: post) < litCount (pre ++ (t1 ++ l :: t2) :: post) := by
  constructor
  · intro env
    have h := hD env
    have hk := hK env
    rw [sopVal_append] at h
    rw [sopVal_append]
    change (sopVal env pre || (termVal env (t1 ++ l :: t2) || sopVal env post)) = f env at h
    change (sopVal env pre || (termVal env (t1 ++ t2) || sopVal env post)) = f env
    rw [termVal_append] at h
    rw [termVal_append] at hk
    rw [termVal_append]
    change (sopVal env pre || ((termVal env t1 && (litVal env l && termVal env t2))
      || sopVal env post)) = f env at h
    revert h hk
    generalize sopVal env pre = a
    generalize termVal env t1 = b
    generalize litVal env l = c
    generalize termVal env t2 = d
    generalize sopVal env post = e
    generalize f env = F
    cases a <;> cases b <;> cases c <;> cases d <;> cases e <;> cases F <;> decide
  · rw [litCount_append, litCount_append, litCount_cons, litCount_cons,
      lits_append, lits_append, lits_cons]
    omega

/-- **Định lý 6.5 (hình thức hóa).** Trong một dạng tuyển chuẩn tắc tối thiểu của f,
không hội sơ cấp nào bỏ được một từ tố mà vẫn là implicant – tức mọi hội sơ cấp
đều là implicant nguyên tố. -/
theorem minimal_terms_are_prime (f : Env → Bool) (d : Sop) (hmin : Minimal f d)
    (pre post : Sop) (t1 t2 : Term) (l : Lit) (hd : d = pre ++ (t1 ++ l :: t2) :: post) :
    ¬ Implicant f (t1 ++ t2) := by
  intro hK
  subst hd
  have h := drop_literal f pre post t1 t2 l hmin.1 hK
  have hle := hmin.2 _ h.1
  have hlt := h.2
  omega

/-! ## 5. Kiểm tra trên ví dụ của giáo trình (Ví dụ 6.7) -/

/-- f = Σm(0,1,2,5,6,7) và dạng tối thiểu x̄ȳ ∨ yz̄ ∨ xz (biến 0 = x, 1 = y, 2 = z). -/
def fCanonical : Sop :=
  [[(0, false), (1, false), (2, false)], [(0, false), (1, false), (2, true)],
   [(0, false), (1, true), (2, false)], [(0, true), (1, false), (2, true)],
   [(0, true), (1, true), (2, false)], [(0, true), (1, true), (2, true)]]

def fMinimal : Sop := [[(0, false), (1, false)], [(1, true), (2, false)], [(0, true), (2, true)]]

/-- Hai dạng bằng nhau trên mọi phép gán của ba biến (Lean duyệt 2³ trường hợp). -/
theorem example_6_7 : ∀ x y z : Bool,
    sopVal (fun i => if i = 0 then x else if i = 1 then y else z) fCanonical =
    sopVal (fun i => if i = 0 then x else if i = 1 then y else z) fMinimal := by
  decide

/-- Dạng tối thiểu dùng 6 từ tố, dạng chuẩn tắc hoàn toàn dùng 18. -/
theorem example_6_7_counts : litCount fMinimal = 6 ∧ litCount fCanonical = 18 := by
  decide

end LogicSynth
