from fastapi import APIRouter, Depends, Path, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Dict, Any

from app.database.connection import get_db
from app.repositories.industry_repository import IndustryRepository
from app.schemas.base import ResponseModel

router = APIRouter()

async def get_industry_repo(session: AsyncSession = Depends(get_db)):
    return IndustryRepository(session)

@router.get("/industries", response_model=ResponseModel[List[str]])
async def get_all_industries(
    repo: IndustryRepository = Depends(get_industry_repo)
):
    from sqlalchemy import select, func
    from app.database.models import IndustryImpact
    
    result = await repo.session.execute(
        select(IndustryImpact.industry).distinct().order_by(IndustryImpact.industry)
    )
    industries = result.scalars().all()
    # Fallback if no data yet
    if not industries:
         industries = [
            "Perbankan", "Manufaktur", "Pertanian", "E-commerce", 
            "Transportasi", "Pariwisata", "Konstruksi", "Energi"
         ]
    return ResponseModel(data=industries)

@router.get("/industry/{industry_name}", response_model=ResponseModel[Dict[str, Any]])
async def get_industry_insights(
    industry_name: str = Path(...),
    repo: IndustryRepository = Depends(get_industry_repo)
):
    from sqlalchemy import select
    from app.database.models import IndustryImpact
    
    # In a real scenario, this would aggregate recent impacts for the industry
    result = await repo.session.execute(
        select(IndustryImpact)
        .where(IndustryImpact.industry == industry_name)
        .order_by(IndustryImpact.created_at.desc())
        .limit(10)
    )
    impacts = result.scalars().all()
    
    risks = []
    opportunities = []
    recommendations = []
    
    for impact in impacts:
        if impact.risk: risks.append(impact.risk)
        if impact.opportunity: opportunities.append(impact.opportunity)
        if impact.recommendation: recommendations.append(impact.recommendation)
        
    # Remove duplicates
    risks = list(set(risks))
    opportunities = list(set(opportunities))
    recommendations = list(set(recommendations))
    
    if not impacts:
        # Fallback dummy data for empty db to fulfill UI requirements
        risks = [f"Potensi penurunan margin di sektor {industry_name} akibat inflasi", "Gangguan rantai pasok global"]
        opportunities = [f"Digitalisasi layanan {industry_name} untuk efisiensi", "Ekspansi pasar baru pasca regulasi"]
        recommendations = ["Tingkatkan cadangan kas", "Investasi pada teknologi otomasi", "Diversifikasi supplier"]

    data = {
        "industry": industry_name,
        "risks": risks,
        "opportunities": opportunities,
        "recommendations": recommendations
    }
    
    return ResponseModel(data=data)


@router.get("/industry/{industry_name}/sentiment", response_model=ResponseModel[Dict[str, Any]])
async def get_industry_sentiment(
    industry_name: str = Path(...),
    repo: IndustryRepository = Depends(get_industry_repo)
):
    """
    Aggregasi sentimen per-industri berdasarkan 10 data IndustryImpact TERBARU.

    Algoritma:
    1. Ambil 10 IndustryImpact terbaru (created_at DESC) untuk industri ini.
       Menggunakan data terbaru agar mencerminkan kondisi ekonomi saat ini,
       bukan data lama yang kebetulan memiliki impact_score tinggi.
    2. Hitung jumlah berita positive, negative, neutral.
    3. Hitung weighted directional score:
       - positive → +confidence, negative → -confidence, neutral → diabaikan
       - Bobot: confidence itu sendiri (bukan impact_score, karena impact_score
         mengukur seberapa besar dampak ke industri, bukan arah sentimen)
    4. Tentukan label berdasarkan majority voting (mana yang lebih banyak)
       dengan dead-zone untuk kasus imbang.
    5. Score = confidence level = seberapa kuat/yakin sentimen tersebut.

    Returns:
        {"sentiment": "positive"|"negative"|"neutral", "score": 0.77, "sample_size": 10}
    """
    from sqlalchemy import select
    from app.database.models import IndustryImpact, Analysis

    result = await repo.session.execute(
        select(IndustryImpact, Analysis)
        .join(Analysis, IndustryImpact.analysis_id == Analysis.id)
        .where(IndustryImpact.industry == industry_name)
        .order_by(IndustryImpact.created_at.desc())
        .limit(10)
    )
    rows = result.all()

    if not rows:
        return ResponseModel(data={"sentiment": "neutral", "score": 0.50, "sample_size": 0})

    # Kumpulkan skor confidence per arah sentimen
    positive_scores = []
    negative_scores = []
    neutral_count = 0

    for impact, analysis in rows:
        confidence = analysis.sentiment_score or 0.50

        if analysis.sentiment == "positive":
            positive_scores.append(confidence)
        elif analysis.sentiment == "negative":
            negative_scores.append(confidence)
        else:
            neutral_count += 1

    pos_count = len(positive_scores)
    neg_count = len(negative_scores)
    total_directional = pos_count + neg_count

    # Jika tidak ada berita directional (semua neutral), kembalikan neutral
    if total_directional == 0:
        return ResponseModel(data={"sentiment": "neutral", "score": 0.55, "sample_size": len(rows)})

    # Hitung rata-rata confidence per arah
    avg_pos_conf = sum(positive_scores) / pos_count if pos_count > 0 else 0.0
    avg_neg_conf = sum(negative_scores) / neg_count if neg_count > 0 else 0.0

    # Hitung aggregate directional strength:
    # positive_strength = jumlah_positif * rata_rata_confidence_positif
    # negative_strength = jumlah_negatif * rata_rata_confidence_negatif
    pos_strength = pos_count * avg_pos_conf
    neg_strength = neg_count * avg_neg_conf
    total_strength = pos_strength + neg_strength

    # Rasio dominasi: seberapa kuat satu arah mendominasi
    dominance_ratio = abs(pos_strength - neg_strength) / total_strength if total_strength > 0 else 0.0

    # Tentukan label:
    # - Jika dominance_ratio < 0.15 → terlalu imbang → neutral
    # - Jika positive mendominasi → positive
    # - Jika negative mendominasi → negative
    if dominance_ratio < 0.15:
        label = "neutral"
        final_score = round(0.50 + dominance_ratio, 2)
    elif pos_strength > neg_strength:
        label = "positive"
        final_score = round(avg_pos_conf, 2)
    else:
        label = "negative"
        final_score = round(avg_neg_conf, 2)

    return ResponseModel(data={
        "sentiment": label,
        "score": final_score,
        "sample_size": len(rows)
    })
