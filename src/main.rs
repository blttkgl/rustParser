use plotters::prelude::*;
use std::collections::BTreeMap;
use std::env;
use std::error::Error;
use std::fs::File;
use std::io::{self, BufRead, BufReader};
use std::path::Path;

type Result<T> = std::result::Result<T, Box<dyn Error>>;

#[derive(Debug)]
struct Record {
    time: String,
    field: String,
    initial: String,
    final_residual: String,
}

fn invalid(message: impl Into<String>) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message.into())
}

fn number(text: &str, description: &str, line: usize) -> Result<f64> {
    let value: f64 = text.parse().map_err(|_| invalid(format!("line {line}: invalid {description}: {text:?}")))?;
    if !value.is_finite() {
        return Err(invalid(format!("line {line}: non-finite {description}: {text:?}")).into());
    }
    Ok(value)
}

fn parse_log(path: &Path) -> Result<Vec<Record>> {
    let reader = BufReader::new(File::open(path)?);
    let mut time: Option<String> = None;
    let mut records = Vec::new();
    for (index, line) in reader.lines().enumerate() {
        let line = line?;
        let line = line.trim();
        let line_number = index + 1;
        if let Some(value) = line.strip_prefix("Time =") {
            let value = value.trim().strip_suffix('s').unwrap_or(value.trim()).trim();
            number(value, "time", line_number)?;
            time = Some(value.to_owned());
        } else if let (Some((_, solver)), Some(time)) = (line.split_once("Solving for "), &time) {
            let malformed = || invalid(format!("line {line_number}: malformed solver residual"));
            let (field, rest) = solver.split_once(',').ok_or_else(malformed)?;
            let (_, rest) = rest.split_once("Initial residual =").ok_or_else(malformed)?;
            let (initial, rest) = rest.split_once(',').ok_or_else(malformed)?;
            let (_, final_residual) = rest.split_once("Final residual =").ok_or_else(malformed)?;
            let final_residual = final_residual.split(',').next().unwrap_or("").trim();
            let field = field.trim();
            let initial = initial.trim();
            if field.is_empty() {
                return Err(invalid(format!("line {line_number}: empty field name")).into());
            }
            if number(initial, "initial residual", line_number)? < 0.0
                || number(final_residual, "final residual", line_number)? < 0.0
            {
                return Err(invalid(format!("line {line_number}: negative residual")).into());
            }
            records.push(Record {
                time: time.clone(),
                field: field.to_owned(),
                initial: initial.to_owned(),
                final_residual: final_residual.to_owned(),
            });
        }
    }
    if records.is_empty() {
        return Err(invalid("no solver residuals found after a Time = line").into());
    }
    Ok(records)
}

fn export_csv(records: &[Record]) -> Result<()> {
    let stdout = io::stdout();
    let mut writer = csv::WriterBuilder::new().terminator(csv::Terminator::Any(b'\n')).from_writer(stdout.lock());
    writer.write_record(["time", "field", "initial_residual", "final_residual"])?;
    for r in records {
        writer.write_record([&r.time, &r.field, &r.initial, &r.final_residual])?;
    }
    writer.flush()?;
    Ok(())
}

fn plot(records: &[Record], output: &Path) -> Result<()> {
    let mut fields: BTreeMap<&str, Vec<(f64, f64)>> = BTreeMap::new();
    for r in records {
        let initial: f64 = r.initial.parse()?;
        if initial > 0.0 {
            fields.entry(&r.field).or_default().push((r.time.parse()?, initial.log10()));
        }
    }
    if fields.is_empty() {
        return Err(invalid("no positive initial residuals to plot on a logarithmic scale").into());
    }
    let points = fields.values().flatten();
    let (mut xmin, mut xmax, mut ymin, mut ymax) = (f64::INFINITY, f64::NEG_INFINITY, f64::INFINITY, f64::NEG_INFINITY);
    for &(x, y) in points {
        xmin = xmin.min(x);
        xmax = xmax.max(x);
        ymin = ymin.min(y);
        ymax = ymax.max(y);
    }
    if xmin == xmax {
        let padding = (xmin.abs() * 0.01).max(1e-12);
        xmin -= padding;
        xmax += padding;
    }
    ymin -= 0.5;
    ymax += 0.5;

    let root = SVGBackend::new(output, (1000, 700)).into_drawing_area();
    root.fill(&WHITE)?;
    let mut chart = ChartBuilder::on(&root)
        .caption("OpenFOAM solver residuals", ("sans-serif", 30))
        .margin(20)
        .x_label_area_size(50)
        .y_label_area_size(85)
        .build_cartesian_2d(xmin..xmax, ymin..ymax)?;
    chart.configure_mesh()
        .x_desc("Simulation time")
        .y_desc("Initial residual")
        .y_label_formatter(&|y| format!("10^{y:.2}"))
        .draw()?;
    for (index, (field, points)) in fields.iter().enumerate() {
        let color = Palette99::pick(index);
        chart.draw_series(LineSeries::new(points.iter().copied(), &color))?
            .label(*field)
            .legend(move |(x, y)| PathElement::new(vec![(x, y), (x + 20, y)], Palette99::pick(index)));
        chart.draw_series(points.iter().map(|&point| Circle::new(point, 2, color.filled())))?;
    }
    chart.configure_series_labels().background_style(WHITE.mix(0.8)).border_style(BLACK).draw()?;
    root.present()?;
    Ok(())
}

fn run() -> Result<()> {
    let args: Vec<_> = env::args_os().skip(1).collect();
    match args.as_slice() {
        [command, log] if command == "csv" => export_csv(&parse_log(Path::new(log))?),
        [command, log, option, output] if command == "plot" && (option == "-o" || option == "--output") => {
            let output = Path::new(output);
            if output.exists() {
                return Err(invalid(format!("output already exists: {}", output.display())).into());
            }
            plot(&parse_log(Path::new(log))?, output)
        }
        _ => Err(invalid("usage: openfoam-log-plot csv LOG | openfoam-log-plot plot LOG -o OUTPUT.svg").into()),
    }
}

fn main() {
    if let Err(error) = run() {
        eprintln!("error: {error}");
        std::process::exit(1);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_all_solver_iterations() {
        let records = parse_log(Path::new("tests/sample.log")).unwrap();
        assert_eq!(records.len(), 4);
        assert_eq!((&records[0].time, &records[0].field, &records[0].initial, &records[0].final_residual),
                   (&"5e-06".to_string(), &"Ux".to_string(), &"1".to_string(), &"2e-05".to_string()));
        assert_eq!(records[2].final_residual, "0");
        assert_eq!(records[3].time, "0.01");
    }
}
