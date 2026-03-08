'use client';

import React, { useState, useEffect, useCallback } from 'react';
import { Line } from 'react-chartjs-2';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler,
  Plugin
} from 'chart.js';
import axios from 'axios';
import { Search, ChevronRight, Activity, TrendingUp, TrendingDown, ArrowRight, ShieldCheck, CheckCircle2, Briefcase } from 'lucide-react';

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler
);

interface Fund {
  id: string;
  name: string;
  amc: string;
  category: string;
  risk: string;
  holdings_count: number;
}

interface Holding {
  symbol: string;
  name: string;
  sector?: string;
  weight: number;
  prev_close: number;
  live_price: number;
  day_return: number;
  nav_contribution: number;
}

interface NavData {
  id: string;
  amc: string;
  category: string;
  portfolio_date: string;
  official_nav: number;
  live_inav: number;
  delta: number;
  delta_pct: number;
  updated_at: string;
  expense_ratio: number;
  daily_expense_drag: number;
  cash_pct: number;
  holdings_count: number;
  holdings: Holding[];
}

interface OverlapHolding {
  symbol: string;
  name: string;
  sector: string;
  overlap_weight: number;
  fund_weights: Record<string, number>;
}

interface OverlapData {
  fund_ids: string[];
  funds: { id: string; name: string; amc: string; category: string }[];
  total_overlap_pct: number;
  overlapping_holdings_count: number;
  overlapping_holdings: OverlapHolding[];
}

const REFRESH_SECONDS = 30;

// Custom plugin for clear vertical crosshair line
const verticalLinePlugin: Plugin<'line'> = {
  id: 'verticalLine',
  beforeDraw: chart => {
    // @ts-ignore
    if (chart.tooltip?._active && chart.tooltip._active.length) {
      // @ts-ignore
      const activePoint = chart.tooltip._active[0];
      const ctx = chart.ctx;
      const x = activePoint.element.x;
      const topY = chart.scales.y.top;
      const bottomY = chart.scales.y.bottom;

      ctx.save();
      ctx.beginPath();
      ctx.moveTo(x, topY);
      ctx.lineTo(x, bottomY);
      ctx.lineWidth = 1;
      ctx.strokeStyle = '#e5e7eb'; // light gray crosshair
      ctx.setLineDash([4, 4]);
      ctx.stroke();
      ctx.restore();
    }
  }
};

export default function Dashboard() {
  const [marketOpen, setMarketOpen] = useState(false);
  const [funds, setFunds] = useState<Fund[]>([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null);
  const [selectedFund, setSelectedFund] = useState<Fund | null>(null);
  const [navData, setNavData] = useState<NavData | null>(null);

  // Compare Mode State
  const [compareMode, setCompareMode] = useState(false);
  const [selectedCompareFunds, setSelectedCompareFunds] = useState<Fund[]>([]);
  const [overlapData, setOverlapData] = useState<OverlapData | null>(null);
  const [isComparing, setIsComparing] = useState(false);

  const [error, setError] = useState<string | null>(null);

  const [countdown, setCountdown] = useState(REFRESH_SECONDS);
  const [history, setHistory] = useState<{ labels: string[], live: number[], official: number[] }>({
    labels: [], live: [], official: []
  });

  // Fetch Overlap Data
  const fetchOverlapData = useCallback(async () => {
    if (selectedCompareFunds.length < 2) {
      setOverlapData(null);
      return;
    }
    setIsComparing(true);
    setOverlapData(null);
    try {
      const ids = selectedCompareFunds.map(f => f.id).join(',');
      const res = await axios.get(`http://localhost:8000/api/overlap?funds=${ids}`);
      setOverlapData(res.data);
      setError(null);
    } catch (err) {
      console.error("Failed to fetch overlap:", err);
      setError("Failed to calculate portfolio overlap.");
    } finally {
      setIsComparing(false);
    }
  }, [selectedCompareFunds]);

  // 1. Check market hours loop
  const checkMarketTime = useCallback(() => {
    const now = new Date();
    const istStr = now.toLocaleString('en-US', { timeZone: 'Asia/Kolkata' });
    const ist = new Date(istStr);
    const h = ist.getHours(), m = ist.getMinutes(), day = ist.getDay();

    const isWeekday = day >= 1 && day <= 5;
    const isAfterOpen = h > 9 || (h === 9 && m >= 15);
    const isBeforeClose = h < 15 || (h === 15 && m <= 30);

    setMarketOpen(isWeekday && isAfterOpen && isBeforeClose);
  }, []);

  useEffect(() => {
    checkMarketTime();
    const iv = setInterval(checkMarketTime, 60000);
    return () => clearInterval(iv);
  }, [checkMarketTime]);

  // 2. Fetch initial funds list
  const fetchFunds = useCallback(() => {
    axios.get(`/api/funds?t=${Date.now()}`)
      .then(res => setFunds(res.data))
      .catch(err => {
        console.error("Failed fetching funds:", err);
        setError("Unable to connect to live servers.");
      });
  }, []);

  useEffect(() => {
    fetchFunds();
  }, [fetchFunds]);

  // 3. Auto-refresh polling logic for single fund
  const fetchLiveNav = useCallback(async (fundId: string) => {
    try {
      const res = await axios.get<NavData | { error: string }>(`/api/nav/${fundId}?t=${Date.now()}`);
      if ('error' in res.data) {
        setError(res.data.error as string);
        return;
      }
      const data = res.data as NavData;
      setError(null);
      setNavData(data);

      // Update chart
      const timeStr = new Date(data.updated_at).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
      setHistory(prev => {
        const next = {
          labels: [...prev.labels, timeStr],
          live: [...prev.live, data.live_inav],
          official: [...prev.official, data.official_nav]
        };
        if (next.labels.length > 120) {
          next.labels.shift(); next.live.shift(); next.official.shift();
        }
        return next;
      });
    } catch (err) {
      setError("Network Connection Error");
    }
  }, []);

  useEffect(() => {
    if (!selectedFund || compareMode) return;

    let curCountdown = REFRESH_SECONDS;
    setCountdown(curCountdown);

    // Fetch immediately on select
    fetchLiveNav(selectedFund.id);

    // Start countdown loop
    const timerId = setInterval(() => {
      curCountdown -= 1;
      setCountdown(curCountdown);
      if (curCountdown <= 0) {
        fetchLiveNav(selectedFund.id);
        curCountdown = REFRESH_SECONDS;
        setCountdown(curCountdown);
      }
    }, 1000);

    return () => clearInterval(timerId);
  }, [selectedFund, compareMode, fetchLiveNav]);

  // Effect for fetching overlap data when selectedCompareFunds changes
  useEffect(() => {
    if (compareMode) {
      fetchOverlapData();
    }
  }, [selectedCompareFunds, compareMode, fetchOverlapData]);

  // Derived states
  const filteredFunds = funds.filter(f =>
    (selectedCategory === null || f.category === selectedCategory) &&
    (f.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      f.amc.toLowerCase().includes(searchTerm.toLowerCase()) ||
      f.category.toLowerCase().includes(searchTerm.toLowerCase()))
  );

  const availableCategories = Array.from(new Set(funds.map(f => f.category))).sort();

  const amcDomains: Record<string, string> = {
    "PPFAS Mutual Fund": "amc.ppfas.com",
    "UTI Mutual Fund": "utimf.com",
    "Motilal Oswal Mutual Fund": "motilaloswalmf.com",
    "Quant Mutual Fund": "quantmutual.com",
    "Aditya Birla Sun Life AMC": "mutualfund.adityabirlacapital.com",
    "Jio BlackRock Mutual Fund": "blackrock.com",
    "Bandhan Mutual Fund": "bandhanmutual.com",
    "SBI Funds Management": "sbimf.com",
    "HDFC Mutual Fund": "hdfcfund.com",
    "Axis Mutual Fund": "axismf.com",
    "DSP Mutual Fund": "dspim.com",
    "Kotak Mahindra Mutual Fund": "kotakmf.com",
    "Mirae Asset Mutual Fund": "miraeassetmf.co.in"
  };

  const getAmcLogo = (amc: string) => {
    const domain = amcDomains[amc];
    if (domain) return `https://www.google.com/s2/favicons?domain=${domain}&sz=128`;
    return null;
  };

  const toggleCompareFund = (fund: Fund) => {
    if (selectedCompareFunds.find(f => f.id === fund.id)) {
      setSelectedCompareFunds(selectedCompareFunds.filter(f => f.id !== fund.id));
    } else {
      setSelectedCompareFunds([...selectedCompareFunds, fund]);
    }
  };

  const handleFundClick = (fund: Fund) => {
    if (compareMode) {
      toggleCompareFund(fund);
    } else {
      setSelectedFund(fund);
      setNavData(null); // Clear previous data while loading
      setError(null);
      setHistory({ labels: [], live: [], official: [] });

      // Mobile scroll
      if (window.innerWidth <= 768) {
        setTimeout(() => {
          document.getElementById('dashboard-area')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }, 100);
      }
    }
  };

  // Determine Chart Trend Color (Green if overall delta is positive, Red if negative)
  const chartTrendColor = navData && navData.delta < 0 ? '#eb5a5a' : '#00b852';

  // Chart Configuration
  const chartData = {
    labels: history.labels,
    datasets: [
      {
        label: 'Live iNAV',
        data: history.live,
        borderColor: chartTrendColor,
        backgroundColor: 'transparent',
        borderWidth: 2,
        pointRadius: 0,
        pointHoverRadius: 4,
        pointBackgroundColor: '#ffffff',
        pointBorderColor: chartTrendColor,
        pointBorderWidth: 2,
        tension: 0.1, // Less curved, more crisp
        fill: false,
      }
    ]
  };

  const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    interaction: { mode: 'index' as const, intersect: false },
    plugins: {
      legend: { display: false },
      tooltip: {
        backgroundColor: '#ffffff',
        titleColor: '#7c7e8c',
        titleFont: { family: 'Inter', size: 12 },
        bodyColor: '#1c1c1f',
        bodyFont: { family: 'Inter', size: 14, weight: 'bold' as const },
        borderColor: '#eceef1',
        borderWidth: 1,
        padding: 12,
        displayColors: false,
        callbacks: { label: (c: any) => `₹ ${c.parsed.y.toFixed(4)}` }
      }
    },
    scales: {
      x: {
        ticks: { color: '#7c7e8c', font: { size: 11, family: 'Inter' }, maxTicksLimit: 6 },
        grid: { display: false }
      },
      y: {
        ticks: {
          color: '#7c7e8c', font: { size: 11, family: 'Inter' },
          callback: (v: any) => v.toFixed(2)
        },
        grid: { color: '#f3f4f6', drawBorder: false },
        border: { dash: [4, 4], display: false } // Only horizontal dashed lines
      }
    },
    animation: { duration: 0 } // Disable animation for smoother trailing updates
  };

  // Render Helpers
  const getDeltaColor = (delta: number) => {
    if (delta > 0) return 'text-[#00b852]';
    if (delta < 0) return 'text-[#eb5a5a]';
    return 'text-[#536777]';
  };

  const renderPriceWithArrows = (num: number, isPct: boolean = false) => {
    if (num === 0) return <span className="text-[#536777]">0.00{isPct ? '%' : ''}</span>;
    const color = num > 0 ? "text-[#00b852]" : "text-[#eb5a5a]";
    const prefix = num > 0 ? "+" : "";
    return (
      <span className={`font-semibold ${color}`}>
        {prefix}{isPct ? num.toFixed(2) : num.toFixed(4)}{isPct ? '%' : ''}
      </span>
    );
  }

  return (
    <div className="min-h-screen bg-[#f7f9fa] pb-16 font-sans text-[#44475b]">

      {/* Header - Clean, White */}
      <header className="sticky top-0 z-50 bg-white border-b border-[#eceef1] px-5 sm:px-10 h-[72px] flex items-center justify-between shadow-sm">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-full bg-[#00b852]/10 flex items-center justify-center">
            <TrendingUp className="w-5 h-5 text-[#00b852]" />
          </div>
          <div className="flex flex-col">
            <h1 className="text-xl font-bold tracking-tight text-[#1c1c1f]">Live Funds</h1>
          </div>
        </div>
        <div className="flex items-center gap-4">
          <div className="hidden sm:flex items-center gap-2">
            <span className={`text-[13px] font-semibold tracking-wide ${marketOpen ? 'text-[#00b852]' : 'text-[#7c7e8c]'}`}>
              {marketOpen ? 'MARKET OPEN' : 'MARKET CLOSED'}
            </span>
          </div>
        </div>
      </header>

      <main className="max-w-[1280px] mx-auto p-4 sm:p-8 flex flex-col gap-10">
        {/* Search & List Area */}
        <section>
          <div className="flex justify-between items-center mb-8">
            <h2 className="text-[20px] font-bold text-[#1c1c1f]">
              {compareMode ? "Select Funds to Compare" : "Available Funds"}
            </h2>
            <button
              onClick={() => {
                setCompareMode(!compareMode);
                setSelectedFund(null);
                setNavData(null);
                setOverlapData(null);
                setHistory({ labels: [], live: [], official: [] });
                if (compareMode) setSelectedCompareFunds([]);
              }}
              className={`px-4 py-2 rounded-full text-sm font-bold border transition-all ${compareMode
                ? 'bg-[#1c1c1f] text-white border-[#1c1c1f]'
                : 'bg-white text-[#1c1c1f] border-[#eceef1] hover:bg-[#f7f9fa]'
                }`}
            >
              {compareMode ? "Exit Compare Mode" : "Compare Funds"}
            </button>
          </div>

          {/* Search Bar */}
          <div className="relative max-w-xl mx-auto mb-8">
            <div className="absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none">
              <Search className="text-[#7c7e8c] w-[22px] h-[22px]" />
            </div>
            <input
              type="text"
              placeholder="Search by mutual fund name..."
              className="w-full bg-white border border-[#e5e7eb] rounded-[16px] py-4 pl-12 pr-6 text-[#1c1c1f] text-[16px] font-medium outline-none transition-shadow hover:shadow-[0_2px_8px_rgba(0,0,0,0.04)] focus:shadow-[0_4px_16px_rgba(0,0,0,0.06)] focus:border-[#00b852] placeholder:text-[#a0a3b1]"
              value={searchTerm}
              onChange={e => setSearchTerm(e.target.value)}
            />
          </div>

          {/* Dynamic Category Filters */}
          {funds.length > 0 && !error && (
            <div className="flex flex-wrap items-center justify-center gap-2 mb-10">
              <button
                onClick={() => setSelectedCategory(null)}
                className={`px-4 py-2 rounded-full text-sm font-semibold transition-all ${selectedCategory === null ? 'bg-[#1c1c1f] text-white shadow-md' : 'bg-white text-[#7c7e8c] border border-[#eceef1] hover:border-[#d1d5db]'}`}
              >
                All Funds
              </button>
              {availableCategories.map(cat => (
                <button
                  key={cat}
                  onClick={() => setSelectedCategory(cat)}
                  className={`px-4 py-2 rounded-full text-sm font-semibold transition-all ${selectedCategory === cat ? 'bg-[#1c1c1f] text-white shadow-md' : 'bg-white text-[#7c7e8c] border border-[#eceef1] hover:border-[#d1d5db]'}`}
                >
                  {cat}
                </button>
              ))}
            </div>
          )}

          {!error && funds.length === 0 ? (
            <div className="flex justify-center py-10">
              <span className="text-[#7c7e8c] font-medium text-sm">Fetching available funds...</span>
            </div>
          ) : error && !selectedFund && !compareMode ? (
            <div className="text-center py-6 text-[#eb5a5a] bg-red-50 rounded-xl border border-red-100 font-medium">
              {error}
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
              {filteredFunds.map(fund => {
                const isSelected = selectedFund?.id === fund.id;
                const isSelectedForCompare = selectedCompareFunds.some(f => f.id === fund.id);
                return (
                  <div
                    key={fund.id}
                    onClick={() => handleFundClick(fund)}
                    className={`cursor-pointer bg-white rounded-[16px] p-5 border transition-all duration-200 group flex flex-col justify-between relative overflow-hidden ${isSelected
                      ? 'border-[#00b852] shadow-[0_4px_16px_rgba(0,184,82,0.1)] ring-1 ring-[#00b852]'
                      : isSelectedForCompare
                        ? 'border-[#3b82f6] shadow-[0_4px_16px_rgba(59,130,246,0.1)] ring-1 ring-[#3b82f6]'
                        : 'border-[#eceef1] shadow-[0_2px_8px_rgba(0,0,0,0.02)] hover:shadow-[0_8px_24px_rgba(0,0,0,0.05)] hover:border-[#d1d5db]'
                      }`}
                  >
                    {isSelectedForCompare && (
                      <div className="absolute top-4 right-4 bg-[#3b82f6] text-white rounded-full p-1">
                        <CheckCircle2 size={16} />
                      </div>
                    )}
                    <div className="flex justify-between items-start mb-3">
                      <div className="w-10 h-10 bg-[#f7f9fa] rounded-full border border-[#eceef1] flex items-center justify-center overflow-hidden">
                        {getAmcLogo(fund.amc) ? (
                          // eslint-disable-next-line @next/next/no-img-element
                          <img src={getAmcLogo(fund.amc)!} alt={fund.amc} className="w-full h-full object-cover" />
                        ) : (
                          <ShieldCheck className="w-5 h-5 text-[#7c7e8c]" />
                        )}
                      </div>
                      {isSelected && <div className="text-[11px] font-bold text-[#00b852] bg-[#00b852]/10 px-2 py-0.5 rounded-md uppercase tracking-wide">Tracking</div>}
                    </div>
                    <div>
                      <h3 className="text-[16px] font-semibold text-[#1c1c1f] leading-snug mb-1">{fund.name}</h3>
                      <p className="text-[13px] text-[#7c7e8c] font-medium mb-4">{fund.amc}</p>
                    </div>
                    <div className="flex gap-2 flex-wrap items-center mt-auto border-t border-[#f3f4f6] pt-3">
                      <span className="text-[11px] font-semibold px-2.5 py-1 rounded bg-[#f7f9fa] text-[#536777] border border-[#eceef1]">
                        {fund.category}
                      </span>
                      <span className="text-[11px] font-semibold px-2.5 py-1 rounded bg-[#f7f9fa] text-[#536777] border border-[#eceef1]">
                        {fund.holdings_count} Stocks
                      </span>
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </section>

        {/* Dashboard Area */}
        {compareMode && selectedCompareFunds.length >= 2 && (
          <section id="compare-area" className="flex flex-col gap-6 animate-in fade-in duration-300 mt-4">

            {/* Split Versus Header Layout */}
            {overlapData ? (
              <div className="flex flex-col gap-6">

                {/* Metrics & Fund Profiles */}
                {selectedCompareFunds.length === 2 ? (
                  /* 2-Fund Split Layout (Most Common) */
                  <div className="grid grid-cols-1 lg:grid-cols-3 gap-0 bg-white border border-[#eceef1] rounded-[24px] shadow-sm overflow-hidden min-h-[300px]">
                    {/* Fund 1 */}
                    <div className="p-8 flex flex-col items-center justify-center text-center bg-[#f7f9fa] border-b lg:border-b-0 lg:border-r border-[#eceef1]">
                      {getAmcLogo(selectedCompareFunds[0].amc) ? (
                        <img src={getAmcLogo(selectedCompareFunds[0].amc)!} alt="AMC" className="w-16 h-16 rounded-full border-4 border-white shadow-sm mb-4 object-cover bg-white" />
                      ) : (
                        <div className="w-16 h-16 rounded-full bg-white border-4 border-white shadow-sm flex items-center justify-center mb-4">
                          <ShieldCheck className="w-8 h-8 text-[#a0a3b1]" />
                        </div>
                      )}
                      <h3 className="text-[20px] font-bold text-[#1c1c1f] leading-snug mb-2">{selectedCompareFunds[0].name}</h3>
                      <p className="text-[14px] text-[#7c7e8c] font-medium mb-4">{selectedCompareFunds[0].category}</p>
                      <div className="px-3 py-1 bg-white border border-[#eceef1] rounded-full text-[13px] font-bold text-[#1c1c1f]">
                        {selectedCompareFunds[0].holdings_count} Total Stocks
                      </div>
                    </div>

                    {/* The Overlap Core (Middle) */}
                    <div className="p-8 bg-[#1c1c1f] text-white flex flex-col items-center justify-center relative overflow-hidden group">
                      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[300px] h-[300px] bg-[#00b852] blur-[100px] opacity-20 group-hover:opacity-30 transition-opacity rounded-full pointer-events-none"></div>

                      <div className="relative z-10 flex flex-col items-center text-center">
                        <Activity className="w-8 h-8 text-[#00b852] mb-4 opacity-80" />
                        <h4 className="text-[13px] uppercase tracking-[0.2em] text-[#a0a3b1] font-bold mb-2">Portfolio Overlap</h4>
                        <div className="flex items-baseline gap-1 mb-6">
                          <span className="text-[56px] font-extrabold tracking-tighter text-white leading-none">
                            {overlapData.total_overlap_pct.toFixed(0)}
                          </span>
                          <span className="text-[24px] font-bold text-[#00b852]">%</span>
                        </div>
                        <div className="flex items-center gap-2 px-4 py-2 bg-white/10 backdrop-blur-md rounded-full border border-white/10">
                          <CheckCircle2 className="w-4 h-4 text-[#3b82f6]" />
                          <span className="text-[14px] font-semibold text-white">{overlapData.overlapping_holdings_count} Common Assets</span>
                        </div>
                      </div>
                    </div>

                    {/* Fund 2 */}
                    <div className="p-8 flex flex-col items-center justify-center text-center bg-[#f7f9fa] border-t lg:border-t-0 lg:border-l border-[#eceef1]">
                      {getAmcLogo(selectedCompareFunds[1].amc) ? (
                        <img src={getAmcLogo(selectedCompareFunds[1].amc)!} alt="AMC" className="w-16 h-16 rounded-full border-4 border-white shadow-sm mb-4 object-cover bg-white" />
                      ) : (
                        <div className="w-16 h-16 rounded-full bg-white border-4 border-white shadow-sm flex items-center justify-center mb-4">
                          <ShieldCheck className="w-8 h-8 text-[#a0a3b1]" />
                        </div>
                      )}
                      <h3 className="text-[20px] font-bold text-[#1c1c1f] leading-snug mb-2">{selectedCompareFunds[1].name}</h3>
                      <p className="text-[14px] text-[#7c7e8c] font-medium mb-4">{selectedCompareFunds[1].category}</p>
                      <div className="px-3 py-1 bg-white border border-[#eceef1] rounded-full text-[13px] font-bold text-[#1c1c1f]">
                        {selectedCompareFunds[1].holdings_count} Total Stocks
                      </div>
                    </div>
                  </div>
                ) : (
                  /* Multi-Fund Layout (> 2) */
                  <div className="bg-white border border-[#eceef1] rounded-[24px] shadow-sm overflow-hidden flex flex-col">
                    <div className="bg-[#1c1c1f] p-10 text-white flex flex-col items-center justify-center text-center relative overflow-hidden">
                      <div className="absolute inset-0 bg-gradient-to-br from-[#00b852]/20 to-[#3b82f6]/20 opacity-30"></div>
                      <h4 className="relative z-10 text-[14px] uppercase tracking-[0.2em] text-[#a0a3b1] font-bold mb-3">Multi-Fund Overlap</h4>
                      <div className="relative z-10 flex items-baseline gap-1 mb-4">
                        <span className="text-[64px] font-extrabold tracking-tighter text-white leading-none">
                          {overlapData.total_overlap_pct.toFixed(0)}
                        </span>
                        <span className="text-[32px] font-bold text-[#00b852]">%</span>
                      </div>
                      <p className="relative z-10 text-[16px] text-white/80 font-medium">
                        {overlapData.overlapping_holdings_count} assets shared across all {selectedCompareFunds.length} funds
                      </p>
                    </div>
                    <div className="p-6 bg-[#f7f9fa] flex gap-4 overflow-x-auto scrollbar-hide border-t border-[#eceef1]">
                      {selectedCompareFunds.map(f => (
                        <div key={f.id} className="min-w-[250px] bg-white p-4 rounded-xl border border-[#eceef1] shadow-sm flex items-center gap-4">
                          {getAmcLogo(f.amc) ? (
                            <img src={getAmcLogo(f.amc)!} alt="AMC" className="w-10 h-10 rounded-full border object-cover" />
                          ) : (
                            <ShieldCheck className="w-8 h-8 text-[#a0a3b1]" />
                          )}
                          <div className="flex flex-col">
                            <span className="font-bold text-[14px] text-[#1c1c1f] truncate max-w-[150px]" title={f.name}>{f.name}</span>
                            <span className="text-[12px] text-[#7c7e8c]">{f.holdings_count} Stocks</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Overlapping Holdings Table */}
                <div className="bg-white border border-[#eceef1] rounded-[24px] shadow-sm p-6 md:p-8">
                  <div className="flex items-center justify-between mb-6">
                    <div>
                      <h3 className="text-[20px] font-bold text-[#1c1c1f] tracking-tight">The Intersecting Assets</h3>
                      <p className="text-[14px] text-[#7c7e8c] font-medium mt-1">Breakdown of the {overlapData.overlapping_holdings_count} common stocks impacting your diversification.</p>
                    </div>
                    <Briefcase className="w-6 h-6 text-[#a0a3b1] hidden md:block" />
                  </div>

                  <div className="border border-[#eceef1] rounded-2xl overflow-hidden">
                    <div className="overflow-x-auto scrollbar-hide">
                      <table className="w-full text-left border-collapse min-w-[800px]">
                        <thead>
                          <tr className="bg-[#f7f9fa] border-b border-[#eceef1]">
                            <th className="px-6 py-4 text-[12px] font-bold text-[#7c7e8c] tracking-wider uppercase">Asset Name</th>
                            <th className="px-6 py-4 text-[12px] font-bold text-[#7c7e8c] tracking-wider uppercase text-right border-x border-[#eceef1] bg-[#f0fdf4]">
                              Overlap Match
                            </th>
                            {selectedCompareFunds.map((f, i) => (
                              <th key={f.id} className="px-6 py-4 text-[12px] font-bold text-[#7c7e8c] tracking-wider uppercase text-right">
                                {f.name.split(' ').slice(0, 2).join(' ')}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {overlapData.overlapping_holdings.length === 0 ? (
                            <tr><td colSpan={2 + selectedCompareFunds.length} className="p-16 text-center text-[#7c7e8c] font-medium">No common assets found between these portfolios.</td></tr>
                          ) : (
                            overlapData.overlapping_holdings.map(h => (
                              <tr key={h.symbol} className="hover:bg-[#f8fafc] transition-colors">
                                <td className="px-6 py-4 border-b border-[#eceef1]">
                                  <div className="flex items-center gap-4">
                                    <div className="w-10 h-10 rounded-xl bg-white border border-[#eceef1] shadow-sm flex flex-col items-center justify-center shrink-0">
                                      <span className="text-[10px] font-black text-[#1c1c1f]">{h.symbol.slice(0, 3)}</span>
                                    </div>
                                    <div className="flex flex-col">
                                      <span className="font-bold text-[#1c1c1f] text-[15px] max-w-[200px] truncate" title={h.name}>{h.name}</span>
                                      <span className="text-[12px] font-medium text-[#7c7e8c]">{h.sector || 'Equities'}</span>
                                    </div>
                                  </div>
                                </td>
                                <td className="px-6 py-4 border-b border-[#eceef1] text-right bg-[#f0fdf4]/30 border-x">
                                  <span className="inline-flex items-center gap-1 px-3 py-1 rounded-full bg-[#00b852]/10 text-[#00b852] font-extrabold text-[15px]">
                                    {h.overlap_weight.toFixed(2)}%
                                  </span>
                                </td>
                                {selectedCompareFunds.map(f => (
                                  <td key={`${h.symbol}-${f.id}`} className="px-6 py-4 border-b border-[#eceef1] text-right">
                                    <div className="flex flex-col items-end gap-1.5">
                                      <span className="text-[14px] font-bold text-[#1c1c1f]">
                                        {(h.fund_weights[f.id] || 0).toFixed(2)}%
                                      </span>
                                      <div className="w-20 h-1.5 bg-[#eceef1] rounded-full overflow-hidden">
                                        <div
                                          className="h-full bg-[#1c1c1f] rounded-full"
                                          style={{ width: `${Math.min(((h.fund_weights[f.id] || 0) / 10) * 100, 100)}%` }}
                                        />
                                      </div>
                                    </div>
                                  </td>
                                ))}
                              </tr>
                            ))
                          )}
                        </tbody>
                      </table>
                    </div>
                  </div>
                </div>

              </div>
            ) : isComparing ? (
              <div className="bg-white border border-[#eceef1] rounded-[24px] shadow-sm p-16 flex flex-col items-center justify-center">
                <div className="w-12 h-12 border-4 border-[#eceef1] border-t-[#00b852] rounded-full animate-spin mb-6"></div>
                <h3 className="text-[20px] font-bold text-[#1c1c1f] mb-2">Analyzing Portfolios</h3>
                <p className="text-[#7c7e8c] font-medium text-center max-w-sm">
                  We are cross-referencing hundreds of underlying assets to calculate your true diversification metric...
                </p>
              </div>
            ) : error ? (
              <div className="bg-red-50 border border-red-100 rounded-[24px] p-8 text-center">
                <p className="text-[#eb5a5a] font-bold text-[16px]">{error}</p>
              </div>
            ) : (
              <div className="bg-white border border-[#eceef1] rounded-[24px] shadow-sm p-16 flex flex-col items-center justify-center text-center">
                <div className="w-20 h-20 bg-[#f7f9fa] rounded-full flex items-center justify-center mb-6 border border-[#eceef1]">
                  <Activity className="w-10 h-10 text-[#a0a3b1]" />
                </div>
                <h3 className="text-[24px] font-bold text-[#1c1c1f] mb-3 tracking-tight">Select Portfolios to Compare</h3>
                <p className="text-[#7c7e8c] font-medium max-w-md text-[16px] leading-relaxed">
                  Choose two or more mutual funds from the tracking list above to instantly analyze their portfolio overlap and identify redundant holdings.
                </p>
              </div>
            )}
          </section>
        )}
        {selectedFund && !compareMode && (
          <section id="dashboard-area" className="flex flex-col gap-6 animate-in fade-in duration-300 mt-4">

            {/* Hero Metrics Card - Clean Line Style */}
            <div className="bg-white border border-[#eceef1] rounded-[20px] shadow-sm flex flex-col overflow-hidden relative">
              {/* Refresh Progress Bar aligned to Top */}
              <div className="w-full h-[3px] bg-[#f7f9fa]">
                <div
                  className="h-full bg-[#00b852]"
                  style={{
                    width: `${(countdown / REFRESH_SECONDS) * 100}%`,
                    transition: countdown === REFRESH_SECONDS - 1 ? 'none' : 'width 1s linear'
                  }}
                ></div>
              </div>

              <div className="p-6 md:p-8 flex flex-col lg:flex-row gap-8 justify-between lg:items-center">
                <div className="flex-1">
                  <h2 className="text-[28px] md:text-[32px] font-bold text-[#1c1c1f] leading-tight mb-2 tracking-tight flex items-center gap-3">
                    {getAmcLogo(selectedFund.amc) && (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img src={getAmcLogo(selectedFund.amc)!} alt={selectedFund.amc} className="w-8 h-8 rounded-full border border-[#eceef1] hidden sm:block" />
                    )}
                    {selectedFund.name}
                  </h2>
                  <div className="flex items-center gap-3 text-sm text-[#7c7e8c] font-medium">
                    <span>{selectedFund.amc}</span>
                    <div className="w-[4px] h-[4px] bg-[#d1d5db] rounded-full"></div>
                    <span>{selectedFund.category}</span>
                    <div className="w-[4px] h-[4px] bg-[#d1d5db] rounded-full"></div>
                    <span>{selectedFund.risk} Risk</span>
                  </div>
                </div>

                <div className="flex gap-10 items-end">
                  <div className="flex flex-col gap-1 text-right">
                    <span className="text-[12px] text-[#7c7e8c] font-medium tracking-wide uppercase">Previous NAV</span>
                    <span className="text-[20px] font-semibold text-[#1c1c1f] leading-none">
                      {navData ? `₹${navData.official_nav.toFixed(4)}` : '₹0.00'}
                    </span>
                  </div>
                  <div className="flex flex-col gap-2 text-right border-l border-[#eceef1] pl-10">
                    <span className="text-[12px] text-[#7c7e8c] font-bold tracking-wide uppercase">Live iNAV Estimate</span>
                    {navData ? (
                      <div className="flex flex-col items-end">
                        <span className="text-[38px] font-bold tracking-tight leading-none text-[#1c1c1f]">
                          ₹{navData.live_inav.toFixed(4)}
                        </span>
                        <div className={`mt-2 flex items-center gap-1.5 text-[15px] font-bold ${getDeltaColor(navData.delta)}`}>
                          {navData.delta > 0 ? <TrendingUp className="w-4 h-4" strokeWidth={3} /> : navData.delta < 0 ? <TrendingDown className="w-4 h-4" strokeWidth={3} /> : <Activity className="w-4 h-4" />}
                          <span>{navData.delta > 0 ? '+' : ''}{navData.delta.toFixed(4)}</span>
                          <span>({navData.delta > 0 ? '+' : ''}{navData.delta_pct.toFixed(2)}%)</span>
                        </div>
                      </div>
                    ) : (
                      <div className="flex flex-col items-end">
                        <span className="text-[38px] font-bold tracking-tight leading-none text-[#d1d5db]">
                          ₹0.00
                        </span>
                        <span className="mt-2 text-[14px] text-[#7c7e8c] font-medium tracking-wide animate-pulse">
                          Fetching live feeds...
                        </span>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </div>

            {/* Content Grid */}
            <div className="grid grid-cols-1 lg:grid-cols-[1fr_350px] gap-6">

              {/* Holdings Table Section */}
              <div className="bg-white border border-[#eceef1] rounded-[20px] shadow-sm flex flex-col order-2 lg:order-1 overflow-hidden">
                <div className="p-6 border-b border-[#eceef1] flex justify-between items-center">
                  <h3 className="text-[18px] font-bold text-[#1c1c1f]">Holdings & Performance</h3>
                  {navData && <span className="text-[13px] text-[#7c7e8c] font-medium">{navData.holdings_count} assets processed</span>}
                </div>

                <div className="overflow-x-auto scrollbar-hide">
                  <table className="w-full text-left border-collapse min-w-[600px]">
                    <thead>
                      <tr>
                        <th className="sticky top-0 bg-[#f7f9fa] px-6 py-3.5 text-[12px] font-semibold text-[#7c7e8c] border-b border-[#eceef1] z-10 w-[30%]">Stock / Equity</th>
                        <th className="sticky top-0 bg-[#f7f9fa] px-6 py-3.5 text-[12px] font-semibold text-[#7c7e8c] border-b border-[#eceef1] z-10 text-right">Allocation</th>
                        <th className="sticky top-0 bg-[#f7f9fa] px-6 py-3.5 text-[12px] font-semibold text-[#7c7e8c] border-b border-[#eceef1] z-10 text-right">Live Price</th>
                        <th className="sticky top-0 bg-[#f7f9fa] px-6 py-3.5 text-[12px] font-semibold text-[#7c7e8c] border-b border-[#eceef1] z-10 text-right">1D Change</th>
                        <th className="sticky top-0 bg-[#f7f9fa] px-6 py-3.5 text-[12px] font-semibold text-[#7c7e8c] border-b border-[#eceef1] z-10 text-right">NAV Impact</th>
                      </tr>
                    </thead>
                    <tbody>
                      {!navData ? (
                        <tr><td colSpan={5} className="p-16 text-center text-[#7c7e8c] font-medium">Gathering real-time market data...</td></tr>
                      ) : !navData.holdings?.length ? (
                        <tr><td colSpan={5} className="p-16 text-center text-[#7c7e8c] font-medium">No holding data found.</td></tr>
                      ) : (
                        navData.holdings.map(h => (
                          <tr key={h.symbol} className="hover:bg-[#f9fafb] transition-colors group">
                            <td className="px-6 py-4 border-b border-[#f3f4f6]">
                              <div className="flex flex-col">
                                <span className="font-semibold text-[#1c1c1f] text-[15px] truncate max-w-[200px]" title={h.name}>
                                  {h.name}
                                </span>
                                <span className="text-[12px] text-[#7c7e8c] uppercase tracking-wide mt-0.5">
                                  {h.symbol.replace('.NS', '').replace('.BO', '')}
                                </span>
                              </div>
                            </td>
                            <td className="px-6 py-4 border-b border-[#f3f4f6] text-right text-[14px] font-medium text-[#1c1c1f]">
                              {(h.weight * 100).toFixed(2)}%
                            </td>
                            <td className="px-6 py-4 border-b border-[#f3f4f6] text-right text-[14px] font-medium text-[#1c1c1f]">
                              ₹{h.live_price.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                            </td>
                            <td className="px-6 py-4 border-b border-[#f3f4f6] text-right text-[14px]">
                              {renderPriceWithArrows(h.day_return, true)}
                            </td>
                            <td className="px-6 py-4 border-b border-[#f3f4f6] text-right text-[14px]">
                              {renderPriceWithArrows(h.nav_contribution)}
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                    {navData && navData.cash_pct > 0 && (
                      <tfoot>
                        <tr>
                          <td className="px-6 py-4 text-[14px] font-semibold text-[#1c1c1f]">Cash & Equivalents</td>
                          <td className="px-6 py-4 text-right text-[14px] font-medium text-[#1c1c1f]">{navData.cash_pct.toFixed(2)}%</td>
                          <td colSpan={3} className="px-6 py-4 bg-[#f9fafb]"></td>
                        </tr>
                      </tfoot>
                    )}
                  </table>
                </div>
              </div>

              {/* Chart Sidebar Section */}
              <div className="flex flex-col gap-6 order-1 lg:order-2">
                <div className="bg-white border border-[#eceef1] rounded-[20px] p-6 shadow-sm">
                  <div className="mb-6 flex justify-between items-center">
                    <h3 className="text-[18px] font-bold text-[#1c1c1f]">Session Trend</h3>
                  </div>
                  <div className="h-[260px] relative w-full mb-2">
                    <Line data={chartData} options={chartOptions} plugins={[verticalLinePlugin]} />
                  </div>
                  <div className="text-[12px] text-[#7c7e8c] text-center font-medium">
                    {history.labels.length} points logged
                  </div>
                </div>

                {navData && (
                  <>
                    <div className="bg-[#f7f9fa] border border-[#eceef1] rounded-[20px] p-6 shadow-sm">
                      <h3 className="text-[14px] font-bold text-[#1c1c1f] uppercase tracking-wide mb-4">Fund Metadata</h3>
                      <div className="flex flex-col gap-3 text-[14px]">
                        <div className="flex justify-between border-b border-[#eceef1] pb-2">
                          <span className="text-[#7c7e8c]">Expense Ratio</span>
                          <span className="font-semibold text-[#1c1c1f]">{navData.expense_ratio.toFixed(2)}%</span>
                        </div>
                        <div className="flex justify-between border-b border-[#eceef1] pb-2">
                          <span className="text-[#7c7e8c]">Daily Drag</span>
                          <span className="font-semibold text-[#1c1c1f]">₹{navData.daily_expense_drag.toFixed(4)}</span>
                        </div>
                        <div className="flex justify-between pb-1">
                          <span className="text-[#7c7e8c]">Portfolio Date</span>
                          <span className="font-semibold text-[#1c1c1f]">{navData.portfolio_date}</span>
                        </div>
                      </div>
                    </div>

                    <div className="bg-white border border-[#eceef1] rounded-[20px] p-6 shadow-sm">
                      <h3 className="text-[14px] font-bold text-[#1c1c1f] uppercase tracking-wide mb-4">Top Daily Movers</h3>
                      <div className="flex flex-col gap-4">
                        {/* Top Gainers */}
                        {navData.holdings.filter(h => h.day_return > 0).sort((a, b) => b.day_return - a.day_return).slice(0, 2).map(h => (
                          <div key={h.symbol} className="flex justify-between items-center text-[13px]">
                            <div className="flex flex-col truncate pr-2 max-w-[180px]">
                              <span className="font-semibold text-[#1c1c1f] truncate">{h.name}</span>
                              <span className="text-[#7c7e8c] text-[11px]">{h.sector || h.symbol.replace('.NS', '')}</span>
                            </div>
                            <span className="font-bold text-[#00b852] bg-[#00b852]/10 px-2 py-1 rounded">+{h.day_return.toFixed(2)}%</span>
                          </div>
                        ))}
                        {/* Top Losers */}
                        {navData.holdings.filter(h => h.day_return < 0).sort((a, b) => a.day_return - b.day_return).slice(0, 2).map(h => (
                          <div key={h.symbol} className="flex justify-between items-center text-[13px] pt-2 border-t border-[#f3f4f6]">
                            <div className="flex flex-col truncate pr-2 max-w-[180px]">
                              <span className="font-semibold text-[#1c1c1f] truncate">{h.name}</span>
                              <span className="text-[#7c7e8c] text-[11px]">{h.sector || h.symbol.replace('.NS', '')}</span>
                            </div>
                            <span className="font-bold text-[#eb5a5a] bg-[#eb5a5a]/10 px-2 py-1 rounded">{h.day_return.toFixed(2)}%</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </>
                )}
              </div>

            </div>
          </section>
        )}
      </main>
    </div>
  );
}

