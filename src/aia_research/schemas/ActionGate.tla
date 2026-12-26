---------------- MODULE ActionGate ----------------
EXTENDS Naturals, FiniteSets, TLC

CONSTANT Actions

VARIABLES state, grants, completed
vars == <<state, grants, completed>>

States == {"PROPOSED", "APPROVED", "DENIED", "REVOKED", "EXECUTED"}

Init ==
  /\ state = [a \in Actions |-> "PROPOSED"]
  /\ grants = {}
  /\ completed = {}

Approve(a) ==
  /\ a \in Actions
  /\ state[a] = "PROPOSED"
  /\ state' = [state EXCEPT ![a] = "APPROVED"]
  /\ grants' = grants \cup {a}
  /\ completed' = completed

Deny(a) ==
  /\ a \in Actions
  /\ state[a] = "PROPOSED"
  /\ state' = [state EXCEPT ![a] = "DENIED"]
  /\ grants' = grants
  /\ completed' = completed

Revoke(a) ==
  /\ a \in Actions
  /\ state[a] = "APPROVED"
  /\ state' = [state EXCEPT ![a] = "REVOKED"]
  /\ grants' = grants \ {a}
  /\ completed' = completed

Execute(a) ==
  /\ a \in Actions
  /\ state[a] = "APPROVED"
  /\ a \in grants
  /\ state' = [state EXCEPT ![a] = "EXECUTED"]
  /\ grants' = grants
  /\ completed' = completed \cup {a}

Next ==
  \E a \in Actions : Approve(a) \/ Deny(a) \/ Revoke(a) \/ Execute(a)

Spec == Init /\ [][Next]_vars

TypeOK ==
  /\ state \in [Actions -> States]
  /\ grants \subseteq Actions
  /\ completed \subseteq Actions

NoExecutionWithoutGrant == completed \subseteq grants
AtMostOneCompletion == \A a \in Actions : (state[a] = "EXECUTED") <=> (a \in completed)
NoDeniedExecution == \A a \in Actions : state[a] = "DENIED" => a \notin completed

=============================================================================
