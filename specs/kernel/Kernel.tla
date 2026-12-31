---- MODULE Kernel ----
(***************************************************************************)
(* The design of manyan-kernel, a Jupyter kernel for TLA+, at the level a  *)
(* notebook user and a Jupyter client see it. See README.md.               *)
(*                                                                         *)
(* A client sends execute_requests, interrupts and restarts. The kernel    *)
(* runs one request at a time. Most cells are quick: a definition added to *)
(* the notebook's module, a whole module, an expression, %reset. A %check  *)
(* runs Manyan as a process of its own, whose output the kernel streams    *)
(* as the process writes it. An interrupt kills that process, not the      *)
(* kernel. A restart replaces the kernel, with an empty module.            *)
(*                                                                         *)
(* `log` holds every message the kernel sends, in the order it sends it,   *)
(* on the shell channel (reply) and on the IOPub channel (the others).     *)
(* `Bugs` seeds a defect for a hunt: a config with `\* expect: NAME        *)
(* violated` shows the invariant NAME sees it.                             *)
(***************************************************************************)
EXTENDS Naturals, Sequences, FiniteSets

CONSTANTS MaxReq,         \* requests the client sends
          MaxLines,       \* lines of output one check writes at most
          MaxInterrupts,
          MaxRestarts,
          Bugs,           \* seeded defects, a set of names
          FairFinish      \* a running check always ends by itself in the end

VARIABLES sent,        \* requests sent so far; the ids are 1..sent
          inbox,       \* requests the kernel has not started
          st,          \* "idle" or "busy"
          stage,       \* of the request being run: "none", "run", "done", "replied"
          cur,         \* the request being run
          count,       \* execution_count of the last request started
          before,      \* the module as the request began
          module,      \* the notebook's module: a sequence of definitions
          procs,       \* ids of the Manyan processes alive
          written,     \* lines the current check's process has written
          got,         \* lines the kernel has streamed on
          outcome,     \* how the process ended: "none", "ok", "failed", "interrupted"
          status,      \* of the current request, once it is decided
          reason,      \* "-", "syntax", "invalid", "failed" or "interrupt"
          hit,         \* ids of requests an interrupt arrived during
          pend,        \* an interrupt kept for a request not yet started
          epoch,       \* kernels started
          interrupts, restarts,
          log

vars == <<sent, inbox, st, stage, cur, count, before, module, procs, written, got,
          outcome, status, reason, hit, pend, epoch, interrupts, restarts, log>>

(***************************************************************************)
(* The module: definitions in order, each using only the ones before it.   *)
(***************************************************************************)
DA  == [name |-> "A", uses |-> {}]
DB  == [name |-> "B", uses |-> {"A"}]
DA2 == [name |-> "A", uses |-> {"B"}]   \* A again, now after B uses A: a cycle
Defs == {DA, DB, DA2}
Mods == {<<DA, DB>>, <<DB>>}            \* <<DB>> uses A, which it lacks

Names(m) == {m[i].name : i \in 1..Len(m)}
Pos(m, n) == IF n \in Names(m) THEN CHOOSE i \in 1..Len(m) : m[i].name = n ELSE Len(m) + 1
Before(m, n) == {m[i].name : i \in 1..(Pos(m, n) - 1)}   \* the names defined above n's place
Put(m, d) == IF d.name \in Names(m) THEN [m EXCEPT ![Pos(m, d.name)] = d] ELSE Append(m, d)

WellFormed(m) == \A i \in 1..Len(m) : /\ m[i].uses \subseteq {m[j].name : j \in 1..(i - 1)}
                                      /\ \A j \in 1..(i - 1) : m[j].name # m[i].name

ValidDef(m, d) == d.uses \subseteq (IF "forward_ref" \in Bugs THEN Names(m) ELSE Before(m, d.name))

(***************************************************************************)
(* Requests and messages                                                   *)
(***************************************************************************)
Req(id, kind, arg, ok) == [id |-> id, kind |-> kind, arg |-> arg, ok |-> ok]
NoReq == Req(0, "none", "-", TRUE)

\* ok: the TLA+ tools accept the cell's text. For a check, arg says the process writes a
\* counterexample ("trace") or not ("-"), whether it then ends well or fails.
Reqs(id) == {Req(id, "def", d, ok) : d \in Defs, ok \in BOOLEAN}
      \cup {Req(id, "module", m, ok) : m \in Mods, ok \in BOOLEAN}
      \cup {Req(id, "check", t, ok) : t \in {"-", "trace"}, ok \in BOOLEAN}
      \cup {Req(id, "comment", "-", TRUE)}
      \cup {Req(id, "eval", "-", ok) : ok \in BOOLEAN}
      \cup {Req(id, "reset", "-", TRUE)}

Msg(t, id, n, s, r) == [t |-> t, id |-> id, ep |-> epoch, n |-> n, status |-> s, reason |-> r]

Idx(id, t) == {i \in 1..Len(log) : log[i].id = id /\ log[i].t = t}
Num(id, t) == Cardinality(Idx(id, t))

Checks(r) == r.kind = "check" /\ r.ok   \* runs as a process

(***************************************************************************)
(* Steps                                                                   *)
(***************************************************************************)
Init == /\ sent = 0 /\ inbox = <<>> /\ st = "idle" /\ stage = "none" /\ cur = NoReq
        /\ count = 0 /\ before = <<>> /\ module = <<>> /\ procs = {} /\ written = 0 /\ got = 0
        /\ outcome = "none" /\ status = "-" /\ reason = "-" /\ hit = {} /\ pend = FALSE
        /\ epoch = 1 /\ interrupts = 0 /\ restarts = 0 /\ log = <<>>

Send == /\ sent < MaxReq
        /\ \E r \in Reqs(sent + 1) : inbox' = Append(inbox, r)
        /\ sent' = sent + 1
        /\ UNCHANGED <<st, stage, cur, count, before, module, procs, written, got, outcome,
                       status, reason, hit, pend, epoch, interrupts, restarts, log>>

Start == /\ st = "idle" /\ inbox # <<>>
         /\ LET r == Head(inbox) IN
            /\ cur' = r
            /\ inbox' = Tail(inbox)
            /\ count' = count + 1
            /\ procs' = IF Checks(r) /\ ~pend THEN procs \cup {r.id} ELSE procs
            /\ outcome' = IF pend THEN "interrupted" ELSE "none"
            /\ log' = Append(log, Msg("busy", r.id, count + 1, "-", "-"))
         /\ pend' = FALSE
         /\ st' = "busy" /\ stage' = "run" /\ before' = module
         /\ written' = 0 /\ got' = 0 /\ status' = "-" /\ reason' = "-"
         /\ UNCHANGED <<sent, module, hit, epoch, interrupts, restarts>>

\* The outcome message: a result, or the error with its place in the cell.
Verdict(s, r) == Msg(IF s = "ok" THEN "result" ELSE "error", cur.id, 0, s, r)

\* A quick cell, run in the kernel's own process.
Run == /\ stage = "run" /\ ~Checks(cur)
       /\ LET aborted == outcome = "interrupted"
              valid == /\ ~aborted /\ cur.ok
                       /\ ~("comment_fails" \in Bugs /\ cur.kind = "comment")
                       /\ (cur.kind = "def" => ValidDef(module, cur.arg))
                       /\ (cur.kind = "module" => WellFormed(cur.arg))
              s == IF valid THEN "ok" ELSE "error"
              r == IF valid THEN "-" ELSE IF aborted THEN "interrupt"
                   ELSE IF cur.ok THEN "invalid" ELSE "syntax"
          IN /\ module' = IF valid
                          THEN CASE cur.kind = "def" -> Put(module, cur.arg)
                                 [] cur.kind = "module" -> cur.arg
                                 [] cur.kind = "reset" -> <<>>
                                 [] OTHER -> module
                          ELSE IF "commit_first" \in Bugs /\ cur.kind = "def" /\ ~aborted
                               THEN Put(module, cur.arg) ELSE module
             /\ status' = s /\ reason' = r
             /\ log' = Append(log, Verdict(s, r))
       /\ stage' = "done"
       /\ UNCHANGED <<sent, inbox, st, cur, count, before, procs, written, got, outcome, hit,
                      pend, epoch, interrupts, restarts>>

\* The process writes a line of output.
Write == /\ stage = "run" /\ cur.id \in procs /\ written < MaxLines
         /\ written' = written + 1
         /\ UNCHANGED <<sent, inbox, st, stage, cur, count, before, module, procs, got, outcome,
                        status, reason, hit, pend, epoch, interrupts, restarts, log>>

\* The kernel passes a line on, as the process writes it: in order, to the request it belongs to.
Stream == /\ stage = "run" /\ Checks(cur) /\ got < written
          /\ got' = got + 1
          /\ log' = Append(log, Msg("stream", cur.id, got + 1, "-", "-"))
          /\ UNCHANGED <<sent, inbox, st, stage, cur, count, before, module, procs, written,
                         outcome, status, reason, hit, pend, epoch, interrupts, restarts>>

\* The process ends by itself, with a verdict or a crash.
Exit == /\ stage = "run" /\ cur.id \in procs
        /\ procs' = procs \ {cur.id}
        /\ \E o \in {"ok", "failed"} : outcome' = o
        /\ UNCHANGED <<sent, inbox, st, stage, cur, count, before, module, written, got,
                       status, reason, hit, pend, epoch, interrupts, restarts, log>>

\* The process has ended and all it wrote has been passed on: the cell is done.
Collect == /\ stage = "run" /\ Checks(cur) /\ cur.id \notin procs /\ outcome # "none"
           /\ got = written
           /\ LET s == IF outcome = "ok" THEN "ok" ELSE "error"
                  r == CASE outcome = "ok" -> "-"
                         [] outcome = "failed" -> "failed"
                         [] OTHER -> "interrupt"
                  shown == cur.arg = "trace" /\ outcome # "interrupted"
                           /\ ~("hide_trace_on_failure" \in Bugs /\ outcome = "failed")
              IN /\ status' = s /\ reason' = r
                 /\ log' = IF shown THEN Append(Append(log, Msg("trace", cur.id, 0, "-", "-")),
                                                Verdict(s, r))
                           ELSE Append(log, Verdict(s, r))
           /\ stage' = "done"
           /\ UNCHANGED <<sent, inbox, st, cur, count, before, module, procs, written, got,
                          outcome, hit, pend, epoch, interrupts, restarts>>

\* Exactly one reply, with the execution count.
Reply == /\ stage = "done"
         /\ log' = Append(log, Msg("reply", cur.id, count, status, reason))
         /\ stage' = "replied"
         /\ UNCHANGED <<sent, inbox, st, cur, count, before, module, procs, written, got,
                        outcome, status, reason, hit, pend, epoch, interrupts, restarts>>

\* The seeded defect "reply_twice": the interrupt's path and the main path both reply.
LateReply == /\ "reply_twice" \in Bugs
             /\ stage = "replied" /\ reason = "interrupt" /\ Num(cur.id, "reply") = 1
             /\ log' = Append(log, Msg("reply", cur.id, count, status, reason))
             /\ UNCHANGED <<sent, inbox, st, stage, cur, count, before, module, procs, written, got,
                            outcome, status, reason, hit, pend, epoch, interrupts, restarts>>

\* After the reply, idle, which says how many lines the process wrote.
Idle == /\ stage = "replied"
        /\ log' = Append(log, Msg("idle", cur.id, written, "-", "-"))
        /\ st' = "idle" /\ stage' = "none" /\ cur' = NoReq
        /\ UNCHANGED <<sent, inbox, count, before, module, procs, written, got, outcome, status,
                       reason, hit, pend, epoch, interrupts, restarts>>

\* An interrupt ends the running check; while idle it is dropped.
Interrupt ==
    /\ interrupts < MaxInterrupts /\ interrupts' = interrupts + 1
    /\ IF st = "busy" /\ stage = "run"
       THEN /\ hit' = hit \cup {cur.id}
            /\ IF cur.id \in procs /\ "ignore_interrupt" \notin Bugs
               THEN /\ procs' = procs \ {cur.id}
                    /\ outcome' = "interrupted"
                    /\ got' = IF "drop_on_interrupt" \in Bugs THEN written ELSE got
               ELSE UNCHANGED <<procs, outcome, got>>
            /\ UNCHANGED pend
       ELSE /\ pend' = (pend \/ (st = "idle" /\ "sticky_interrupt" \in Bugs))
            /\ UNCHANGED <<hit, procs, outcome, got>>
    /\ UNCHANGED <<sent, inbox, st, stage, cur, count, before, module, written, status, reason,
                   epoch, restarts, log>>

\* A restart: the kernel and its process end, a new kernel starts with an empty module.
Restart == /\ restarts < MaxRestarts /\ restarts' = restarts + 1
           /\ epoch' = epoch + 1
           /\ procs' = IF "no_kill" \in Bugs THEN procs ELSE {}
           /\ count' = IF "count_kept" \in Bugs THEN count ELSE 0
           /\ inbox' = <<>> /\ st' = "idle" /\ stage' = "none" /\ cur' = NoReq
           /\ module' = <<>> /\ before' = <<>> /\ written' = 0 /\ got' = 0 /\ outcome' = "none"
           /\ status' = "-" /\ reason' = "-" /\ pend' = FALSE
           /\ UNCHANGED <<sent, hit, interrupts, log>>

Next == Send \/ Start \/ Run \/ Write \/ Stream \/ Exit \/ Collect \/ Reply \/ LateReply
        \/ Idle \/ Interrupt \/ Restart

Fair == /\ WF_vars(Start) /\ WF_vars(Run) /\ WF_vars(Stream) /\ WF_vars(Collect)
        /\ WF_vars(Reply) /\ WF_vars(Idle)
        /\ (FairFinish => WF_vars(Exit))

Spec == Init /\ [][Next]_vars /\ Fair

(***************************************************************************)
(* Invariants                                                              *)
(***************************************************************************)
TypeOK == /\ st \in {"idle", "busy"} /\ stage \in {"none", "run", "done", "replied"}
          /\ (st = "idle") = (stage = "none")
          /\ got <= written /\ written <= MaxLines
          /\ outcome \in {"none", "ok", "failed", "interrupted"}

\* The module is always well formed: each definition uses only those above it, once each.
ModuleOk == WellFormed(module)

\* A cell that fails leaves the module as it was; only a definition, a module or %reset changes it.
FailedKeeps == stage \in {"done", "replied"} /\ status = "error" => module = before
OnlyDefsChange == stage \in {"done", "replied"} /\ cur.kind \notin {"def", "module", "reset"}
                  => module = before

\* A cell of only comments does nothing: it succeeds, with no output.
CommentDoesNothing == stage \in {"done", "replied"} /\ cur.kind = "comment"
                      => status = "ok" /\ module = before
                         /\ Idx(cur.id, "stream") = {} /\ Idx(cur.id, "trace") = {}

\* A definition that works replaces its operator where it stood, or is added at the end;
\* nothing else moves.
RedefReplaces ==
    stage \in {"done", "replied"} /\ cur.kind = "def" /\ status = "ok" =>
        LET d == cur.arg IN
        /\ module[Pos(before, d.name)] = d
        /\ Len(module) = IF d.name \in Names(before) THEN Len(before) ELSE Len(before) + 1
        /\ \A i \in 1..Len(before) : before[i].name # d.name => module[i] = before[i]

\* Of the messages of one request: busy first, with the next execution count;
\* its output in order, then one outcome, then one reply with the same count, then idle.
Ordered ==
    \A i \in 1..Len(log) :
        LET m == log[i] IN
        CASE m.t = "busy" ->
                /\ \A j \in 1..(i - 1) : log[j].id # m.id
                /\ m.n = 1 + Cardinality({j \in 1..(i - 1) : log[j].t = "busy" /\ log[j].ep = m.ep})
                \* one request at a time: the one before is idle, or ended with its kernel
                /\ \A j \in 1..(i - 1) : (log[j].t = "busy" /\ log[j].ep = m.ep)
                       => \E k \in j..(i - 1) : log[k].t = "idle" /\ log[k].id = log[j].id
          [] m.t = "stream" ->
                /\ Num(m.id, "busy") = 1 /\ \A j \in Idx(m.id, "busy") : j < i
                /\ \A t \in {"result", "error", "reply", "idle"} : \A j \in Idx(m.id, t) : j > i
                /\ m.n = 1 + Cardinality({j \in Idx(m.id, "stream") : j < i})
          [] m.t = "trace" ->
                /\ \A j \in Idx(m.id, "busy") : j < i
                /\ \A t \in {"trace", "result", "error", "reply", "idle"} : \A j \in Idx(m.id, t) : j >= i
          [] m.t \in {"result", "error"} ->
                /\ \A j \in Idx(m.id, "busy") : j < i
                /\ \A t \in {"result", "error", "reply", "idle"} : \A j \in Idx(m.id, t) : j >= i
          [] m.t = "reply" ->
                /\ \A j \in Idx(m.id, "busy") : j < i
                /\ \A t \in {"reply", "idle"} : \A j \in Idx(m.id, t) : j >= i
                /\ \A j \in Idx(m.id, "busy") : log[j].n = m.n
                /\ (m.status = "error") = (Num(m.id, "error") = 1)
          [] m.t = "idle" ->
                /\ \A j \in Idx(m.id, "reply") : j < i
                /\ Num(m.id, "reply") >= 1
                /\ \A j \in Idx(m.id, "idle") : j >= i

\* Exactly one execute_reply for a request, and never for one not started.
ReplyOnce == \A id \in 1..sent : Num(id, "reply") <= 1 /\ (Num(id, "reply") = 1 => Num(id, "busy") = 1)

\* A check whose process wrote a counterexample shows it, though the check then failed: the error
\* comes after the trace, never instead of it. Not so when the check was interrupted.
TraceShown == stage \in {"done", "replied"} /\ Checks(cur) /\ cur.arg = "trace"
              /\ outcome \in {"ok", "failed"} => Num(cur.id, "trace") = 1

\* Idle comes only when every line the process wrote has been streamed.
NoLoss == \A i \in 1..Len(log) : log[i].t = "idle" => Num(log[i].id, "stream") = log[i].n

\* An interrupt makes a request fail only if it arrived while that request was running.
OnlyInterrupted == \A i \in 1..Len(log) :
    log[i].t = "reply" /\ log[i].reason = "interrupt" => log[i].id \in hit

\* A process lives only while its request runs, and a restart or an idle kernel leaves none.
NoOrphan == /\ procs \subseteq IF st = "busy" THEN {cur.id} ELSE {}
            /\ st = "idle" => procs = {}

(***************************************************************************)
(* Liveness                                                                *)
(***************************************************************************)
\* With no restart, a request sent is answered. Needs FairFinish: a check may run for ever
\* unless it is interrupted.
Answered == \A id \in 1..MaxReq : (sent >= id) ~> (Num(id, "reply") = 1)

\* An interrupt that reaches a running check ends it: the kernel is idle again,
\* though the check would never have ended.
InterruptEnds == [](stage = "run" /\ Checks(cur) /\ cur.id \in hit => <>(st = "idle"))

====
