//! A lower bound on bytes retained by one complete JSON file buffer.
//! Use the exact dependencies built for the pinned rg binary. No external files.
use grep::{printer::JSONBuilder, regex::RegexMatcher, searcher::SearcherBuilder};
use std::io::{self, Read};
use termcolor::{BufferWriter, ColorChoice};

struct Lines {
    remaining: usize,
}

impl Read for Lines {
    fn read(&mut self, data: &mut [u8]) -> io::Result<usize> {
        let n = self.remaining.min(data.len());
        for byte in &mut data[..n] {
            *byte = if self.remaining % 2 == 0 { b'x' } else { b'\n' };
            self.remaining -= 1;
        }
        Ok(n)
    }
}

// A real channel transfer of the concrete printer buffer. Moving the result
// need not copy the JSON bytes; it does not reduce their size either.
fn move_to_collector(buffer: termcolor::Buffer) -> termcolor::Buffer {
    let allocation = buffer.as_slice().as_ptr();
    let (tx, rx) = std::sync::mpsc::sync_channel(1);
    let worker = std::thread::spawn(move || tx.send(buffer).unwrap());
    let received = rx.recv().unwrap();
    worker.join().unwrap();
    assert_eq!(received.as_slice().as_ptr(), allocation);
    received
}

fn main() {
    let output = BufferWriter::stdout(ColorChoice::Never);
    let matcher = RegexMatcher::new("x").unwrap();
    let mut previous = 0;
    for lines in [128, 2048, 32768] {
        let bytes = 2 * lines;
        let mut printer = JSONBuilder::new().build(output.buffer());
        SearcherBuilder::new()
            .build()
            .search_reader(
                &matcher,
                Lines { remaining: bytes },
                printer.sink_with_path(&matcher, "one"),
            )
            .unwrap();
        let mut buffer = move_to_collector(printer.into_inner());
        let records = buffer.as_slice().iter().filter(|&&b| b == b'\n').count();
        assert_eq!(records, lines + 2); // begin, each matching line, end
        let live = buffer.len();
        assert!(live > 100 * lines && live > previous);
        previous = live;
        buffer.clear();
        let retained = buffer.into_inner().capacity();
        assert!(retained >= live);
        println!("input={bytes} records={records} pending={live} capacity_after_clear={retained}");
    }
}
