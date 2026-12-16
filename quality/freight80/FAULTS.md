# Separate movement repair check

Test whether automated feedback leads to functional repairs beyond level data. Use the fourth run's movement file as a passing control. Change one thing per disposable project, doubling the move increment, allowing chain pushes or allowing moves after a win. These faults are injected by a test fixture. Count none of them as original model mistakes.

Start each target blank. Send the faulty file through the same proposal path and require its rejection before writing. Let the Jetson model see only the usual retry request with the rejected source and test feedback. Give it up to three calls with thinking off and the original 5,120-token limit. Require a verified replacement, then separately check reachable moves against the independent oracle. Record whether each accepted repair matches the control exactly.

Freeze these [inputs](faults.sha256) before generation. Leave the finished game untouched. Stop with the existing guard and remove the forward after testing. Use a fresh private directory with the same guarded tunnel for `python3 -B -m quality.freight80.faults DIRECTORY PORT`.
