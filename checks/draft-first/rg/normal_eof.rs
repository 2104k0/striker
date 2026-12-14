//! Normal EOF of the b04 proposal, using the channel crate pinned by ripgrep.
//! No errors, no cancellation, a finite one-file input. Not a full rg build.
use crossbeam_channel::{bounded, select, Receiver};
use std::thread;

#[derive(Debug, PartialEq)]
enum State {
    Eof,
    Wait,
}

// The probe uses default to observe whether the original blocking select
// would have anything to do. Nobody sends another value after this call.
fn state(rx: &Receiver<u64>, cancel: &Receiver<()>) -> State {
    select! {
        recv(rx) -> msg => {
            assert!(msg.is_err(), "the only value was already processed");
            State::Eof
        },
        recv(cancel) -> _ => panic!("normal completion must not rely on cancel"),
        default => State::Wait,
    }
}

fn main() {
    for move_work in [false, true] {
        for drop_parent_result in [false, true] {
            let (cancel_tx, cancel) = bounded::<()>(0);
            let (work_tx, work) = bounded::<u64>(32);
            let (result_tx, result) = bounded::<u64>(32);
            if move_work {
                thread::scope(|s| s.spawn(move || work_tx.send(1).unwrap()).join().unwrap());
            } else {
                thread::scope(|s| s.spawn(|| work_tx.send(1).unwrap()).join().unwrap());
            }
            let worker = result_tx.clone();
            if drop_parent_result {
                drop(result_tx);
            }
            // One worker has just returned the only result.
            worker.send(work.recv().unwrap()).unwrap();
            assert_eq!(result.recv().unwrap(), 1);

            let w = state(&work, &cancel);
            if w == State::Eof {
                drop(worker);
            }
            let r = state(&result, &cancel);
            println!("move work={move_work} drop original result={drop_parent_result}: {w:?} {r:?}");
            assert_eq!(w == State::Eof, move_work);
            assert_eq!(r == State::Eof, move_work && drop_parent_result);
            drop(cancel_tx);
        }
    }
}
