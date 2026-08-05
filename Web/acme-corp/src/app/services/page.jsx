export default function ServicesPage() {
  const services = [
    { title: "Cloud Infrastructure", desc: "Scalable and secure cloud architecture deployment." },
    { title: "Cybersecurity Audits", desc: "Comprehensive vulnerability assessment and pentesting." },
    { title: "Enterprise Software", desc: "Custom business solutions tailored to your needs." },
    { title: "Data Analytics", desc: "Deep insights and machine learning models for big data." }
  ];

  return (
    <div className="flex-1 max-w-5xl mx-auto w-full p-8 font-sans">
      <h1 className="text-3xl font-bold text-gray-900 dark:text-white mb-2">Our Services</h1>
      <p className="text-gray-500 dark:text-gray-400 mb-8">Empowering businesses with next-generation technology.</p>
      
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {services.map((svc, i) => (
          <div key={i} className="bg-white dark:bg-black p-6 rounded-xl shadow-sm border border-gray-100 dark:border-zinc-800 hover:border-blue-500 transition-colors cursor-pointer">
            <h3 className="text-xl font-semibold text-gray-800 dark:text-gray-200 mb-2">{svc.title}</h3>
            <p className="text-gray-600 dark:text-gray-400">{svc.desc}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
