"use client";

export default function OfflineNotice({ error, onRetry }: { error: string; onRetry?: () => void }) {
  const offline = /fetch|network|abort|timeout|Failed/i.test(error);
  return (
    <div className="m-3 rounded-lg px-3 py-2.5 text-[11px] info-box-amber">
      <div className="font-semibold text-[var(--amber)]">
        {offline ? "Backend API is not reachable" : "Request failed"}
      </div>
      <div className="mt-0.5 text-[var(--tx2)]">
        {offline ? (
          <>Start it from the project root: <code className="font-mono text-[10px]">.venv/bin/uvicorn backend.app:app --port 8000</code></>
        ) : (
          error
        )}
      </div>
      {onRetry && (
        <button onClick={onRetry} className="mt-2 rounded-md px-2.5 py-1 text-[10.5px] font-semibold text-white bg-[var(--amber)] hover:brightness-110">
          Retry
        </button>
      )}
    </div>
  );
}
