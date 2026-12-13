import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Play, RefreshCw } from "lucide-react";
import { forecastApi, marketApi } from "../lib/api";
import { useAuth } from "../lib/auth-context";
import TickerSearch from "../components/ticker-search";
import ForecastChart from "../components/forecast-chart";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { cn } from "@/lib/utils";

const HISTORY_LIMIT = 10;

function formatPrice(value: number) {
  return `$${value.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export default function ForecastPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const { data: forecastRole } = useQuery({
    queryKey: ["forecast-my-role"],
    queryFn: forecastApi.getMyRole,
  });
  const [ticker, setTicker] = useState("AAPL");
  const [modelType, setModelType] = useState("auto");
  const [horizon, setHorizon] = useState(10);
  const [jobId, setJobId] = useState<string | null>(null);
  const [resultId, setResultId] = useState<string | null>(null);
  const [historyModel, setHistoryModel] = useState("all");
  const [historyOffset, setHistoryOffset] = useState(0);
  const [jobsOffset, setJobsOffset] = useState(0);
  const [btModel, setBtModel] = useState("naive");
  const [btHorizon, setBtHorizon] = useState(10);
  const [btOrigins, setBtOrigins] = useState(3);
  const [btRunId, setBtRunId] = useState<string | null>(null);
  const effectiveRole = forecastRole?.role ?? user?.role;
  const isAnalyst = effectiveRole === "analyst" || effectiveRole === "admin";
  const isAdmin = effectiveRole === "admin";

  const dates = useMemo(() => {
    const from = new Date();
    from.setDate(from.getDate() - 450);
    return { from: from.toISOString(), to: new Date().toISOString() };
  }, [ticker]);

  const { data: ohlcv } = useQuery({
    queryKey: ["forecast-history-bars", ticker],
    queryFn: () => marketApi.getOHLCV(ticker, dates.from, dates.to, "1d"),
    enabled: !!ticker,
  });

  const { data: job } = useQuery({
    queryKey: ["forecast-job", jobId],
    queryFn: () => forecastApi.getJob(jobId!),
    enabled: !!jobId && !resultId,
    refetchInterval: (query) => (query.state.data?.status === "FAILED" ? false : 3000),
  });

  useEffect(() => {
    if (job?.status === "COMPLETED" && job.forecast_id) setResultId(job.forecast_id);
  }, [job]);

  const { data: result } = useQuery({
    queryKey: ["forecast-result", resultId],
    queryFn: () => forecastApi.getResult(resultId!),
    enabled: !!resultId,
  });

  const { data: history } = useQuery({
    queryKey: ["forecast-history", ticker, historyModel, historyOffset],
    queryFn: () => forecastApi.getHistory({
      ticker,
      model_type: historyModel === "all" ? undefined : historyModel,
      limit: HISTORY_LIMIT,
      offset: historyOffset,
    }),
  });

  const { data: models, refetch: refetchModels } = useQuery({
    queryKey: ["forecast-models", ticker],
    queryFn: () => forecastApi.getModels(ticker),
    enabled: !!ticker,
  });

  const { data: allJobs } = useQuery({
    queryKey: ["forecast-all-jobs", jobsOffset],
    queryFn: () => forecastApi.listJobs(HISTORY_LIMIT, jobsOffset),
    enabled: isAdmin,
  });

  const { data: backtest } = useQuery({
    queryKey: ["forecast-backtest", btRunId],
    queryFn: () => forecastApi.getBacktest(btRunId!),
    enabled: !!btRunId,
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "COMPLETED" || status === "FAILED" ? false : 5000;
    },
  });
  const runBacktest = useMutation({
    mutationFn: () =>
      forecastApi.createBacktest({ ticker, model_type: btModel, horizon: btHorizon, origins: btOrigins }),
    onSuccess: (data) => setBtRunId(data.id),
  });

  const createJob = useMutation({
    mutationFn: () => forecastApi.createJob({ ticker, model_type: modelType, horizon }),
    onSuccess: (created) => {
      setResultId(null);
      setJobId(created.id);
    },
  });

  const trainModels = useMutation({
    mutationFn: () => forecastApi.train(ticker, modelType),
    onSuccess: () => setTimeout(() => refetchModels(), 3000),
  });

  const modelStatus = useMutation({
    mutationFn: ({ id, action }: { id: string; action: "activate" | "archive" }) =>
      action === "activate" ? forecastApi.activate(id) : forecastApi.archive(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["forecast-models", ticker] }),
  });

  useEffect(() => {
    if (result) {
      setHistoryOffset(0);
      queryClient.invalidateQueries({ queryKey: ["forecast-history"] });
      queryClient.invalidateQueries({ queryKey: ["forecast-models"] });
    }
  }, [result, queryClient]);

  const selectTicker = (value: string) => {
    setTicker(value);
    setJobId(null);
    setResultId(null);
    setHistoryOffset(0);
  };

  const openResult = (id: string, job: string) => {
    setResultId(id);
    setJobId(job);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const activeModels = models?.items.filter((model) => model.status === "ACTIVE") ?? [];
  const isRunning = job && ["PENDING", "RUNNING"].includes(job.status) && !result;

  return (
    <div className="p-5 space-y-4 max-w-7xl mx-auto">
      <div className="flex items-center justify-between gap-4 flex-wrap">
        <div>
          <h1 className="text-xl font-semibold text-foreground">Forecasting</h1>
          <p className="text-sm text-muted-foreground">Daily prices, time-series models and machine learning</p>
        </div>
        <TickerSearch className="w-64" onSelect={selectTicker} placeholder="Search ticker…" />
      </div>

      <div className="bg-card border border-border rounded-lg p-4 flex items-end gap-3 flex-wrap">
        <div className="min-w-28">
          <label className="text-xs text-muted-foreground">Ticker</label>
          <Input value={ticker} onChange={(event) => selectTicker(event.target.value.toUpperCase())} className="mt-1 font-mono" />
        </div>
        <div className="w-44">
          <label className="text-xs text-muted-foreground">Model</label>
          <Select value={modelType} onValueChange={setModelType}>
            <SelectTrigger className="mt-1"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value="auto">Auto (best validation)</SelectItem>
              <SelectItem value="naive">Naive baseline</SelectItem>
              <SelectItem value="arima">ARIMA</SelectItem>
              <SelectItem value="hgb">Gradient boosting</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div className="w-32">
          <label className="text-xs text-muted-foreground">Trading days</label>
          <Input
            type="number"
            min={1}
            max={20}
            value={horizon}
            onChange={(event) => setHorizon(Math.max(1, Math.min(20, Number(event.target.value))))}
            className="mt-1"
          />
        </div>
        <Button onClick={() => createJob.mutate()} disabled={createJob.isPending || !!isRunning} className="gap-2">
          <Play className="w-4 h-4" />{createJob.isPending ? "Creating…" : "Run forecast"}
        </Button>
        {isAnalyst && (
          <Button variant="outline" onClick={() => trainModels.mutate()} disabled={trainModels.isPending} className="gap-2">
            <RefreshCw className="w-4 h-4" />{trainModels.isPending ? "Queuing…" : "Train models"}
          </Button>
        )}
        {(createJob.isError || trainModels.isError) && (
          <p className="w-full text-xs text-destructive">{String(createJob.error || trainModels.error)}</p>
        )}
      </div>

      {job && !result && (
        <div className={cn(
          "border rounded-lg px-4 py-3 text-sm",
          job.status === "FAILED" ? "border-destructive/40 text-destructive" : "border-border text-muted-foreground",
        )}>
          Status: <span className="font-mono font-medium">{job.status}</span>
          {job.status !== "FAILED" && <span> · polling every 3 seconds</span>}
          {job.error && <p className="mt-1">{job.error}</p>}
        </div>
      )}

      <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
        {[
          { label: "Current price", value: result ? formatPrice(result.base_price) : "—" },
          { label: "End of horizon", value: result ? formatPrice(result.final_price) : "—" },
          { label: "Absolute change", value: result ? `${result.absolute_change >= 0 ? "+" : ""}${result.absolute_change.toFixed(2)}` : "—" },
          { label: "Expected change", value: result ? `${result.percent_change >= 0 ? "+" : ""}${result.percent_change.toFixed(2)}%` : "—" },
        ].map((item) => (
          <div key={item.label} className="bg-card border border-border rounded-md px-3 py-3">
            <p className="text-xs text-muted-foreground">{item.label}</p>
            <p className="text-lg font-mono font-medium mt-1">{item.value}</p>
          </div>
        ))}
      </div>

      <div className="bg-card border border-border rounded-lg overflow-hidden">
        <div className="flex items-center gap-3 px-4 py-3 border-b border-border">
          <h2 className="text-sm font-medium">{ticker} · history and forecast</h2>
          {result && <Badge variant="secondary">{result.model_type.toUpperCase()} · {result.horizon}d</Badge>}
          {result && (
            <Button variant="ghost" size="sm" className="ml-auto gap-2" onClick={() => forecastApi.exportCsv(result.id)}>
              <Download className="w-4 h-4" /> CSV
            </Button>
          )}
        </div>
        <div className="p-2">
          <ForecastChart bars={ohlcv?.bars ?? []} result={result ?? null} />
        </div>
        {result && (
          <p className="px-4 pb-3 text-xs text-muted-foreground">
            Model trained for {ticker}; forecast base date {result.base_date}. The upper and lower lines represent the 90% interval.
          </p>
        )}
      </div>

      <div className="bg-card border border-border rounded-lg overflow-hidden">
        <div className="px-4 py-3 border-b border-border">
          <h2 className="text-sm font-medium">Model comparison and versions</h2>
          <p className="text-xs text-muted-foreground">Auto selection uses validation RMSE, never test metrics.</p>
        </div>
        <Table>
          <TableHeader><TableRow>
            <TableHead>Model</TableHead><TableHead>Version</TableHead><TableHead>Status</TableHead>
            <TableHead>Validation RMSE</TableHead><TableHead>Test RMSE</TableHead><TableHead>MAPE</TableHead>
            <TableHead>Training period</TableHead>{isAdmin && <TableHead>Actions</TableHead>}
          </TableRow></TableHeader>
          <TableBody>
            {(models?.items ?? []).slice(0, 20).map((model) => {
              const validation = model.metrics.find((metric) => metric.split === "validation" && metric.horizon === 0);
              const test = model.metrics.find((metric) => metric.split === "test" && metric.horizon === 0);
              return (
                <TableRow key={model.id}>
                  <TableCell className="font-mono uppercase">{model.model_type}</TableCell>
                  <TableCell>v{model.version}</TableCell>
                  <TableCell><Badge variant={model.status === "ACTIVE" ? "default" : "secondary"}>{model.status}</Badge></TableCell>
                  <TableCell>{validation?.rmse.toFixed(3) ?? model.validation_score?.toFixed(3) ?? "—"}</TableCell>
                  <TableCell>{test?.rmse.toFixed(3) ?? "—"}</TableCell>
                  <TableCell>{test ? `${test.mape.toFixed(2)}%` : "—"}</TableCell>
                  <TableCell className="text-xs">{model.training_start} — {model.training_end}</TableCell>
                  {isAdmin && (
                    <TableCell className="space-x-1">
                      {model.status !== "ACTIVE" && <Button size="sm" variant="ghost" onClick={() => modelStatus.mutate({ id: model.id, action: "activate" })}>Activate</Button>}
                      {model.status !== "ARCHIVED" && <Button size="sm" variant="ghost" onClick={() => modelStatus.mutate({ id: model.id, action: "archive" })}>Archive</Button>}
                    </TableCell>
                  )}
                </TableRow>
              );
            })}
            {activeModels.length === 0 && (models?.items.length ?? 0) === 0 && (
              <TableRow><TableCell colSpan={isAdmin ? 8 : 7} className="text-center text-muted-foreground py-8">No trained models yet. Run a forecast to train the selected model.</TableCell></TableRow>
            )}
          </TableBody>
        </Table>
      </div>

      <div className="bg-card border border-border rounded-lg overflow-hidden">
        <div className="flex items-center gap-3 px-4 py-3 border-b border-border">
          <h2 className="text-sm font-medium">Forecast history</h2>
          <Select value={historyModel} onValueChange={(value) => { setHistoryModel(value); setHistoryOffset(0); }}>
            <SelectTrigger className="w-40 ml-auto h-8"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All models</SelectItem><SelectItem value="naive">Naive</SelectItem>
              <SelectItem value="arima">ARIMA</SelectItem><SelectItem value="hgb">Gradient boosting</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <Table>
          <TableHeader><TableRow>
            <TableHead>Date</TableHead><TableHead>Ticker</TableHead><TableHead>Model</TableHead>
            <TableHead>Horizon</TableHead><TableHead>Base</TableHead><TableHead>Forecast</TableHead><TableHead>Change</TableHead><TableHead />
          </TableRow></TableHeader>
          <TableBody>
            {(history?.items ?? []).map((item) => (
              <TableRow key={item.id}>
                <TableCell>{new Date(item.created_at).toLocaleDateString()}</TableCell>
                <TableCell className="font-mono">{item.ticker}</TableCell><TableCell className="uppercase">{item.model_type}</TableCell>
                <TableCell>{item.horizon}d</TableCell><TableCell>{formatPrice(item.base_price)}</TableCell>
                <TableCell>{formatPrice(item.final_price)}</TableCell>
                <TableCell className={item.percent_change >= 0 ? "text-success" : "text-destructive"}>{item.percent_change.toFixed(2)}%</TableCell>
                <TableCell><Button size="sm" variant="ghost" onClick={() => openResult(item.id, item.job_id)}>Open</Button></TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        <div className="flex items-center justify-between px-4 py-3 border-t border-border text-xs text-muted-foreground">
          <span>{history?.total ?? 0} results</span>
          <div className="flex gap-2">
            <Button size="sm" variant="outline" disabled={historyOffset === 0} onClick={() => setHistoryOffset(Math.max(0, historyOffset - HISTORY_LIMIT))}>Previous</Button>
            <Button size="sm" variant="outline" disabled={historyOffset + HISTORY_LIMIT >= (history?.total ?? 0)} onClick={() => setHistoryOffset(historyOffset + HISTORY_LIMIT)}>Next</Button>
          </div>
        </div>
      </div>

      {isAnalyst && (
        <div className="bg-card border border-border rounded-lg overflow-hidden">
          <div className="px-4 py-3 border-b border-border flex flex-wrap items-center gap-3">
            <div className="mr-auto">
              <h2 className="text-sm font-medium">Backtesting</h2>
              <p className="text-xs text-muted-foreground">Out-of-sample check on historical cutoffs for {ticker}</p>
            </div>
            <Select value={btModel} onValueChange={setBtModel}>
              <SelectTrigger className="w-36 h-8"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="naive">Naive</SelectItem>
                <SelectItem value="arima">ARIMA</SelectItem>
                <SelectItem value="hgb">Gradient boosting</SelectItem>
              </SelectContent>
            </Select>
            <Input type="number" min={1} max={20} value={btHorizon} className="w-20 h-8"
              onChange={(e) => setBtHorizon(Number(e.target.value))} title="Horizon, days" />
            <Input type="number" min={2} max={10} value={btOrigins} className="w-20 h-8"
              onChange={(e) => setBtOrigins(Number(e.target.value))} title="Origins" />
            <Button size="sm" onClick={() => runBacktest.mutate()}
              disabled={runBacktest.isPending || backtest?.status === "RUNNING" || backtest?.status === "PENDING"}>
              <Play className="w-3 h-3 mr-1" /> Run
            </Button>
          </div>
          {runBacktest.error && <p className="px-4 py-2 text-xs text-destructive">{String(runBacktest.error)}</p>}
          {backtest && (
            <div className="px-4 py-3 space-y-2">
              <div className="flex items-center gap-2 text-xs text-muted-foreground">
                <Badge variant={backtest.status === "FAILED" ? "destructive" : backtest.status === "COMPLETED" ? "default" : "secondary"}>
                  {backtest.status}
                </Badge>
                <span>{backtest.model_type} · h={backtest.horizon} · origins={backtest.origins}</span>
                {backtest.period_start && <span>{backtest.period_start} … {backtest.period_end}</span>}
              </div>
              {backtest.error && <p className="text-xs text-destructive">{backtest.error}</p>}
              {backtest.metrics.length > 0 && (
                <Table>
                  <TableHeader><TableRow>
                    <TableHead>Horizon</TableHead><TableHead>MAE</TableHead><TableHead>RMSE</TableHead>
                    <TableHead>MAPE, %</TableHead><TableHead>Direction acc.</TableHead>
                  </TableRow></TableHeader>
                  <TableBody>
                    {backtest.metrics.map((m) => (
                      <TableRow key={m.horizon}>
                        <TableCell>{m.horizon === 0 ? "avg" : m.horizon}</TableCell>
                        <TableCell>{m.mae.toFixed(3)}</TableCell>
                        <TableCell>{m.rmse.toFixed(3)}</TableCell>
                        <TableCell>{m.mape.toFixed(2)}</TableCell>
                        <TableCell>{m.direction_accuracy.toFixed(3)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </div>
          )}
        </div>
      )}

      {isAdmin && (
        <div className="bg-card border border-border rounded-lg overflow-hidden">
          <div className="px-4 py-3 border-b border-border">
            <h2 className="text-sm font-medium">All forecast jobs</h2>
            <p className="text-xs text-muted-foreground">Admin view across all users</p>
          </div>
          <Table>
            <TableHeader><TableRow>
              <TableHead>Created</TableHead><TableHead>Ticker</TableHead><TableHead>Model</TableHead>
              <TableHead>Horizon</TableHead><TableHead>Status</TableHead><TableHead>Error</TableHead><TableHead />
            </TableRow></TableHeader>
            <TableBody>
              {(allJobs?.items ?? []).map((item) => (
                <TableRow key={item.id}>
                  <TableCell className="text-xs">{new Date(item.created_at).toLocaleString()}</TableCell>
                  <TableCell className="font-mono">{item.ticker}</TableCell>
                  <TableCell className="uppercase">{item.model_type}</TableCell>
                  <TableCell>{item.horizon}d</TableCell>
                  <TableCell>
                    <Badge variant={item.status === "FAILED" ? "destructive" : item.status === "COMPLETED" ? "default" : "secondary"}>
                      {item.status}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-xs text-muted-foreground max-w-48 truncate" title={item.error ?? ""}>{item.error ?? "—"}</TableCell>
                  <TableCell>
                    {item.forecast_id && (
                      <Button size="sm" variant="ghost" onClick={() => openResult(item.forecast_id!, item.id)}>Open</Button>
                    )}
                  </TableCell>
                </TableRow>
              ))}
              {(allJobs?.items.length ?? 0) === 0 && (
                <TableRow><TableCell colSpan={7} className="text-center text-muted-foreground py-8">No jobs yet</TableCell></TableRow>
              )}
            </TableBody>
          </Table>
          <div className="flex items-center justify-between px-4 py-3 border-t border-border text-xs text-muted-foreground">
            <span>{allJobs?.total ?? 0} jobs</span>
            <div className="flex gap-2">
              <Button size="sm" variant="outline" disabled={jobsOffset === 0} onClick={() => setJobsOffset(Math.max(0, jobsOffset - HISTORY_LIMIT))}>Previous</Button>
              <Button size="sm" variant="outline" disabled={jobsOffset + HISTORY_LIMIT >= (allJobs?.total ?? 0)} onClick={() => setJobsOffset(jobsOffset + HISTORY_LIMIT)}>Next</Button>
            </div>
          </div>
        </div>
      )}

      <p className="text-xs text-muted-foreground leading-relaxed">
        Forecasts are analytical estimates based on historical data, not investment recommendations. Model accuracy is not guaranteed.
      </p>
    </div>
  );
}
