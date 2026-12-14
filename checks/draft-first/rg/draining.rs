//! R4 post-panic schedule. A state model, not a modified search engine.
//! Workers A and B have a common receiver; A obtains jobs 0 and 1, B the rest.
use std::collections::BTreeSet;
use std::sync::mpsc::{sync_channel, TryRecvError::Empty};

fn model(retire_faulted_worker: bool) {
    let window = (2usize * 4).clamp(64, 1024);
    let (release, permits) = sync_channel::<()>(window);
    let (enqueue, work) = sync_channel::<usize>(window);
    for _ in 0..window {
        release.send(()).unwrap();
    }
    for seq in 0..window {
        permits.recv().unwrap();
        enqueue.send(seq).unwrap();
    }

    // The failure at 0 is caught. Its empty result completes 0 and permits
    // assignment of W, while worker A is still the first to call recv again.
    assert_eq!(work.recv().unwrap(), 0);
    let mut next = 1;
    release.send(()).unwrap();
    permits.recv().unwrap();
    enqueue.send(window).unwrap();

    if !retire_faulted_worker {
        // R4: draining is true. recv THEN continue, no result for job 1.
        assert_eq!(work.recv().unwrap(), 1);
    }
    // B returns every remaining job to the collector in order.
    let mut pending = BTreeSet::new();
    while let Ok(seq) = work.try_recv() {
        assert!(pending.insert(seq));
        while pending.remove(&next) {
            next += 1;
            release.try_send(()).unwrap();
        }
    }
    // There is another input item. Keep enqueue and release connected:
    // a blocked dispatcher is not allowed to close them on normal completion.
    assert_eq!(work.try_recv(), Err(Empty));
    let can_dispatch = permits.try_recv();
    println!("retire={retire_faulted_worker} next={next} pending={} permit={can_dispatch:?}",
             pending.len());
    if retire_faulted_worker {
        assert_eq!((next, pending.len(), can_dispatch), (window + 1, 0, Ok(())));
    } else {
        assert_eq!((next, pending.len(), can_dispatch), (1, window - 1, Err(Empty)));
    }
    drop((enqueue, release));
}

fn main() {
    model(false);
    model(true);
}
