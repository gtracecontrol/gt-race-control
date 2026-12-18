const JSON_HEADERS = {
  "content-type": "application/json; charset=utf-8",
  "cache-control": "no-store",
};

function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: JSON_HEADERS,
  });
}

function parseDuration(value) {
  const match = /^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$/.exec(value || "");
  if (!match) return null;
  return Number(match[1] || 0) * 3600
    + Number(match[2] || 0) * 60
    + Number(match[3] || 0);
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/api/youtube-home") {
      if (request.method !== "GET") return json({ error: "Use GET to load YouTube discovery." }, 405);
      if (!env.YOUTUBE_API_KEY) return json({ error: "YouTube discovery is not configured. Add the YOUTUBE_API_KEY secret to the brycky Cloudflare Worker." }, 503);
      const category = (url.searchParams.get("category") || "").trim();
      if (category && !/^\\d{1,3}$/.test(category)) return json({ error: "Invalid YouTube category." }, 400);
      try {
        const params = new URLSearchParams({
          part: "snippet",
          chart: "mostPopular",
          regionCode: "US",
          maxResults: "24",
          key: env.YOUTUBE_API_KEY,
        });
        if (category) params.set("videoCategoryId", category);
        const response = await fetch("https://www.googleapis.com/youtube/v3/videos?" + params);
        const data = await response.json();
        if (!response.ok) {
          const reason = data?.error?.errors?.[0]?.reason;
          if (reason === "quotaExceeded" || reason === "dailyLimitExceeded") return json({ error: "YouTube discovery has reached its daily API quota. Try again tomorrow." }, 429);
          return json({ error: "YouTube could not load popular videos. Check the API key and YouTube Data API v3 settings." }, 502);
        }
        const items = data.items || [];
        const ids = items.map(item => item.id).filter(Boolean);
        let detailsById = new Map();
        if (ids.length) {
          const detailsParams = new URLSearchParams({ part: "contentDetails,statistics,status", id: ids.join(","), key: env.YOUTUBE_API_KEY });
          const detailsResponse = await fetch("https://www.googleapis.com/youtube/v3/videos?" + detailsParams);
          const detailsData = detailsResponse.ok ? await detailsResponse.json() : { items: [] };
          detailsById = new Map((detailsData.items || []).map(item => [item.id, item]));
        }
        const videos = items.filter(item => {
          const status = detailsById.get(item.id)?.status;
          return !status || status.embeddable !== false;
        }).map(item => {
          const snippet = item.snippet || {};
          const details = detailsById.get(item.id) || {};
          const thumbs = snippet.thumbnails || {};
          return {
            id: item.id,
            title: snippet.title || "Untitled video",
            channelTitle: snippet.channelTitle || "",
            channelId: snippet.channelId || null,
            publishedAt: snippet.publishedAt || null,
            thumbnail: thumbs.maxres?.url || thumbs.high?.url || thumbs.medium?.url || thumbs.default?.url || "",
            duration: parseDuration(details.contentDetails?.duration),
            viewCount: details.statistics?.viewCount != null ? Number(details.statistics.viewCount) : null,
          };
        });
        return new Response(JSON.stringify({ videos, category: category || "all", updatedAt: new Date().toISOString() }), {
          headers: { ...JSON_HEADERS, "cache-control": "public, max-age=600, s-maxage=600" },
        });
      } catch (error) {
        return json({ error: "Unable to reach YouTube right now. Please try again." }, 502);
      }
    }

    if (url.pathname === "/api/youtube-live") {
      if (request.method !== "GET") return json({ error: "Use GET to find the live broadcast." }, 405);
      if (!env.YOUTUBE_API_KEY) return json({ error: "YouTube API is not configured. Add the YOUTUBE_API_KEY secret to the brycky Cloudflare Worker." }, 503);
      try {
        const params = new URLSearchParams({
          part: "snippet",
          channelId: "UC-yHapH6mW1ceZ_5PDUf1_g",
          eventType: "live",
          type: "video",
          order: "date",
          maxResults: "1",
          key: env.YOUTUBE_API_KEY,
        });
        const response = await fetch("https://www.googleapis.com/youtube/v3/search?" + params);
        const data = await response.json();
        if (!response.ok) return json({ error: "YouTube could not check GTWorld's live broadcasts. Check the YouTube Data API key and quota." }, 502);
        const live = (data.items || []).find(item => item.id?.videoId);
        if (!live) return json({ videoId: null, title: null });
        return new Response(JSON.stringify({
          videoId: live.id.videoId,
          title: live.snippet?.title || "GTWorld live broadcast",
          channelTitle: live.snippet?.channelTitle || "GTWorld",
        }), { headers: { ...JSON_HEADERS, "cache-control": "no-store" } });
      } catch (error) {
        return json({ error: "Unable to reach YouTube to find the GTWorld live broadcast." }, 502);
      }
    }

    if (url.pathname !== "/api/youtube-search") {
      return env.ASSETS.fetch(request);
    }

    if (request.method !== "GET") {
      return json({ error: "Use GET to search YouTube." }, 405);
    }

    const query = (url.searchParams.get("q") || "").trim().slice(0, 100);
    const searchType = url.searchParams.get("type") === "channel" ? "channel" : "video";
    if (query.length < 2) {
      return json({ error: "Enter at least two characters to search." }, 400);
    }
    if (!env.YOUTUBE_API_KEY) {
      return json({
        error: "YouTube search is not configured yet. Add the YOUTUBE_API_KEY secret to the brycky Cloudflare Worker.",
      }, 503);
    }

    const searchParams = new URLSearchParams({
      part: "snippet",
      type: "video,channel",
      maxResults: "50",
      safeSearch: "moderate",
      regionCode: "US",
      q: query,
      key: env.YOUTUBE_API_KEY,
    });

    try {
      const searchResponse = await fetch(
        "https://www.googleapis.com/youtube/v3/search?" + searchParams,
      );
      const searchData = await searchResponse.json();
      if (!searchResponse.ok) {
        const reason = searchData?.error?.errors?.[0]?.reason;
        if (reason === "quotaExceeded" || reason === "dailyLimitExceeded") {
          return json({ error: "YouTube search has reached its daily API quota. Try again tomorrow." }, 429);
        }
        return json({ error: "YouTube search could not complete. Check the API key and YouTube Data API v3 settings." }, 502);
      }

      const videosFound = (searchData.items || []).filter((item) => item.id?.videoId);
      const channels = (searchData.items || []).filter((item) => item.id?.channelId).map((item) => {
        const snippet = item.snippet || {};
        const thumbnails = snippet.thumbnails || {};
        return {
          id: item.id.channelId,
          title: snippet.title || "Untitled channel",
          description: snippet.description || "",
          thumbnail: thumbnails.high?.url || thumbnails.medium?.url || thumbnails.default?.url || "",
        };
      });

      const ids = videosFound.map((item) => item.id.videoId);
      let detailsById = new Map();
      if (ids.length) {
        const detailsParams = new URLSearchParams({
          part: "contentDetails,statistics,status",
          id: ids.join(","),
          key: env.YOUTUBE_API_KEY,
        });
        const detailsResponse = await fetch(
          "https://www.googleapis.com/youtube/v3/videos?" + detailsParams,
        );
        const detailsData = detailsResponse.ok ? await detailsResponse.json() : { items: [] };
        detailsById = new Map((detailsData.items || []).map((item) => [item.id, item]));
      }

      const videos = videosFound.filter((item) => {
        const status = detailsById.get(item.id.videoId)?.status;
        return !status || status.embeddable !== false;
      }).map((item) => {
        const id = item.id.videoId;
        const snippet = item.snippet || {};
        const details = detailsById.get(id) || {};
        const thumbnails = snippet.thumbnails || {};
        return {
          id,
          title: snippet.title || "Untitled video",
          channelTitle: snippet.channelTitle || "",
          channelId: snippet.channelId || null,
          publishedAt: snippet.publishedAt || null,
          thumbnail: thumbnails.medium?.url || thumbnails.high?.url || thumbnails.default?.url || "",
          duration: parseDuration(details.contentDetails?.duration),
          viewCount: details.statistics?.viewCount != null
            ? Number(details.statistics.viewCount)
            : null,
        };
      });

      return new Response(JSON.stringify({ videos, channels }), {
        headers: { ...JSON_HEADERS, "cache-control": "public, max-age=60" },
      });
    } catch (error) {
      return json({ error: "Unable to reach YouTube right now. Please try again." }, 502);
    }
  },
};
