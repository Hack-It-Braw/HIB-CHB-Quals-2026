export const dynamic = "force-dynamic";

export default function AdminPage() {
  const flag = process.env.GZCTF_FLAG || "HIBCHB26{fake_flag_for_testing}";

  return (
    <div className="flex flex-col flex-1 items-center justify-center min-h-screen bg-gray-50 dark:bg-zinc-900 font-sans p-8">
      <main className="w-full max-w-2xl p-8 bg-white dark:bg-black shadow-lg rounded-xl border-t-4 border-blue-600">
        <div className="flex justify-between items-center mb-6">
          <h1 className="text-3xl font-bold text-gray-800 dark:text-gray-100">
            Internal Dashboard
          </h1>
          <div className="px-3 py-1 bg-green-100 text-green-700 text-sm font-medium rounded-full">
            Admin Access
          </div>
        </div>

        <p className="text-gray-600 dark:text-gray-400 mb-8">
          Welcome back, Administrator. Here are the confidential system
          parameters.
        </p>

        <div className="bg-gray-100 dark:bg-zinc-800 p-6 rounded-lg mb-6 font-mono">
          <h2 className="text-sm text-gray-500 dark:text-gray-400 uppercase tracking-wider mb-2">
            System Initialization Flag
          </h2>
          <div className="text-xl font-bold text-gray-900 dark:text-white break-all">
            {flag}
          </div>
        </div>

        <div className="text-sm text-gray-500 dark:text-gray-400 mt-8 pt-4 border-t border-gray-200 dark:border-zinc-800">
          <p>Acme Corp Internal Network - Confidential</p>
        </div>
      </main>
    </div>
  );
}
