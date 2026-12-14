//! Reduced channel-ownership test for the b03 proposal. Not ripgrep code.
//! A permitted schedule is selected explicitly, without sleep or a stuck thread.
use std::sync::{
    atomic::{AtomicBool, Ordering::SeqCst},
    mpsc::{sync_channel, SyncSender, TryRecvError},
};
use std::thread;

#[derive(Clone, Copy, Debug)]
enum End {
    Printed,
    BrokenPipe,
    QuietMatch,
}

fn printer(tx: &SyncSender<()>, quit: &AtomicBool, end: End) {
    match end {
        End::Printed => tx.send(()).unwrap(),
        End::BrokenPipe => quit.store(true, SeqCst),
        End::QuietMatch => {
            // A worker has already found the match when the printer inspects it.
            assert!(quit.load(SeqCst));
        }
    }
}

fn case(end: End, keep_in_dispatcher: bool) {
    let window = (2 * 4).max(16);
    let (tx, rx) = sync_channel::<()>(window);
    let quit = AtomicBool::new(false);
    for _ in 0..window {
        tx.send(()).unwrap();
    }
    for _ in 0..window {
        rx.recv().unwrap();
    }

    // Job W+1 passed its flag check before cancellation. Let the printer finish
    // before the following recv. This is the only possible token-returning role.
    assert!(!quit.load(SeqCst));
    if matches!(end, End::QuietMatch) {
        quit.store(true, SeqCst);
    }
    let result = if keep_in_dispatcher {
        thread::scope(|s| s.spawn(|| printer(&tx, &quit, end)).join().unwrap());
        let status = rx.try_recv();
        drop(tx);
        status
    } else {
        let flag = &quit;
        thread::scope(|s| s.spawn(move || printer(&tx, flag, end)).join().unwrap());
        rx.try_recv()
    };
    let expected = match end {
        End::Printed => Ok(()),
        _ if keep_in_dispatcher => Err(TryRecvError::Empty),
        _ => Err(TryRecvError::Disconnected),
    };
    assert_eq!(result, expected);
    assert_eq!(quit.load(SeqCst), !matches!(end, End::Printed));
    // Once all senders have been dropped, even the retained case disconnects.
    assert_eq!(rx.try_recv(), Err(TryRecvError::Disconnected));
    println!("{end:?} retained={keep_in_dispatcher} {result:?}");
}

fn main() {
    for end in [End::Printed, End::BrokenPipe, End::QuietMatch] {
        case(end, true);
        case(end, false);
    }
}
