//! Reading a Takt-Bauer run journal (kern_bauen.txt) for the comparison programs vergleich, pflueck_fit and schraeg (#367).
//! One place for what was written three times (GG 161; Daniel 30.11.2026 21:03 "Du kennst deine fehler dann merze sie aus").

/// Tick each plan entry stood: "bau tick T nr K" (built by the Kern) or "steht tick 1 nr K" (sent while held, stood at tick 0).
pub fn bautakte(text: &str, eintraege: usize) -> Vec<Option<i32>> {
    let mut spiel = vec![None; eintraege];
    for z in text.lines() {
        let w: Vec<&str> = z.split_whitespace().collect();
        if z.starts_with("bau tick ") {
            if let (Some(Ok(tick)), Some(Ok(nr))) = (w.get(2).map(|s| s.parse::<i32>()), w.get(4).map(|s| s.parse::<usize>())) {
                if nr < eintraege {
                    spiel[nr] = Some(tick);
                }
            }
        }
    }
    for z in text.lines().filter(|z| z.starts_with("steht tick 1 ")) {
        let w: Vec<&str> = z.split_whitespace().collect();
        if let Some(Ok(nr)) = w.get(4).map(|s| s.parse::<usize>()) {
            if nr < eintraege && spiel[nr].is_none() {
                spiel[nr] = Some(0);
            }
        }
    }
    spiel
}

/// The ticks idle peasants got a job: every drop of "ohne_arbeit tick T a -> b" counts a - b jobs at T.
pub fn arbeitsbeginn(text: &str) -> Vec<i32> {
    let mut jobs = Vec::new();
    for z in text.lines().filter(|z| z.starts_with("ohne_arbeit tick ")) {
        let w: Vec<&str> = z.split_whitespace().collect();
        if let (Some(Ok(tick)), Some(Ok(vor)), Some(Ok(nach))) =
            (w.get(2).map(|s| s.parse::<i32>()), w.get(3).map(|s| s.parse::<i32>()), w.get(5).map(|s| s.parse::<i32>())) {
            for _ in 0..(vor - nach).max(0) {
                jobs.push(tick);
            }
        }
    }
    jobs
}

/// The k-th farmer start goes to the k-th farm by build tick; farms without a start get `ende`.
pub fn starts_nach_bau(built: &[i32], starts: &[i32], ende: i32) -> Vec<i32> {
    let mut order: Vec<usize> = (0..built.len()).collect();
    order.sort_by_key(|&k| (built[k], k));
    let mut arr = vec![ende; built.len()];
    for (rank, &k) in order.iter().enumerate() {
        if let Some(&t) = starts.get(rank) {
            arr[k] = t;
        }
    }
    arr
}

#[cfg(test)]
mod tests {
    use super::*;

    const J: &str = "plan tick 1 spieler 1 eintraege 3\nohne_arbeit tick 1 -1 -> 0 (leute 0)\nsteht tick 1 nr 0 typ 19 (193,320) versuche 1\n\
                     ohne_arbeit tick 200 0 -> 1 (leute 1)\nbau tick 904 nr 2 typ 32 (188,326) holz 3 gold 15 versuch 1\n\
                     ohne_arbeit tick 529 1 -> 0 (leute 1)\nohne_arbeit tick 729 2 -> 0 (leute 3)\n";

    #[test]
    fn liest_bautakte_und_arbeitsbeginn() {
        assert_eq!(bautakte(J, 3), vec![Some(0), None, Some(904)]);
        assert_eq!(arbeitsbeginn(J), vec![529, 729, 729]);
        // farm 1 built first gets the first start, farm 0 the second, farm 2 none
        assert_eq!(starts_nach_bau(&[50, 10, 90], &[529, 729], 19200), vec![729, 529, 19200]);
    }
}
