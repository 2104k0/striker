//! D4 boundary test: the returned iterator object is not the yielded item.
//! Minimal replacement item; the real return type is HiArgs::sort, lines 784–789.
use std::thread;

type Haystack = u64;

fn order<'a, I>(items: I) -> Box<dyn Iterator<Item = Haystack> + 'a>
where
    I: Iterator<Item = Haystack> + 'a,
{
    Box::new(items)
}

fn main() {
    let items = order(1..=3);
    // Compiling with --cfg transfer_iter intentionally fails with E0277.
    #[cfg(transfer_iter)]
    let result = thread::scope(|s| s.spawn(move || items.sum::<u64>()).join().unwrap());

    // Keep traversal here; send its values to the worker instead.
    #[cfg(not(transfer_iter))]
    let result = thread::scope(|s| {
        let (tx, rx) = std::sync::mpsc::sync_channel(1);
        let worker = s.spawn(move || rx.iter().sum::<u64>());
        for item in items {
            tx.send(item).unwrap();
        }
        drop(tx);
        worker.join().unwrap()
    });
    assert_eq!(result, 6);
    println!("local iterator, transferred items: {result}");
}
