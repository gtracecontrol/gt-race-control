// Historical event data kept separate from the dashboard UI.
// Source: official Adelaide Grand Final Race 1 classification and NATSOFT lap chart.
window.GTWC_EVENT_DATA = {
  event: {
    id: "adelaide-2026-r1",
    series: "GT World Challenge Australia",
    season: 2026,
    eventName: "Adelaide Grand Final",
    session: "Race 1",
    circuit: "Adelaide Parklands Circuit",
    country: "Australia",
    date: "2026-11-28",
    laps: 37,
    turns: 15,
    status: "historical",
    dataSources: ["SRO final classification", "NATSOFT lap chart"]
  },
  sample: [
 {overall:1,car:92,drivers:'Laurin Heinrich / Yasser Shahin',team:'The Bend EMB · Porsche 992 GT3R EVO',cls:'PRO-AM',classPos:1,laps:37,fastest:'1:17.8518',gap:'LEADER',classGap:'LEADER'},
 {overall:2,car:268,drivers:'Alex Peroni / Mark Rosser',team:'Team BRM · Audi R8 LMS EVO II',cls:'PRO-AM',classPos:2,laps:37,fastest:'1:17.9153',gap:'+0.515',classGap:'+0.515'},
 {overall:3,car:181,drivers:'Will Davison / Renee Gracie',team:'OnlyFans Racing · Ferrari 296 GT3',cls:'PRO-AM',classPos:3,laps:37,fastest:'1:18.1190',gap:'+0.278',classGap:'+0.793'},
 {overall:4,car:23,drivers:'Josh Buchan / Cameron Campbell',team:'Zagame Autosport · Ferrari 296 GT3',cls:'PRO-AM',classPos:4,laps:37,fastest:'1:18.0392',gap:'+0.339',classGap:'+1.132'},
 {overall:5,car:26,drivers:'Jaxon Evans / Elliott Schutte',team:'ARGT · Ferrari 296 GT3',cls:'PRO-AM',classPos:5,laps:37,fastest:'1:18.8219',gap:'+0.319',classGap:'+1.451'},
 {overall:6,car:1,drivers:'Frédéric Vervisch / Brad Schumacher',team:'Kelso Electrical / Team MPC · Audi R8 LMS EVO II',cls:'PRO-AM',classPos:6,laps:37,fastest:'1:17.7943',gap:'+0.298',classGap:'+1.749'},
 {overall:7,car:66,drivers:'Scott Andrews / Paul Lucchitti',team:'Move My Wheels by Tigani · Mercedes-AMG GT3 EVO',cls:'PRO-AM',classPos:7,laps:37,fastest:'1:17.7785',gap:'+1.330',classGap:'+3.079'},
 {overall:8,car:56,drivers:'Oscar Targett / Shane Smollen',team:'Kollosche AMG by Tigani · Mercedes-AMG GT3 EVO',cls:'PRO-AM',classPos:8,laps:37,fastest:'1:18.3938',gap:'+0.499',classGap:'+3.578'},
 {overall:9,car:666,drivers:'Garnett Patterson / John-Paul Drake',team:'Team BRM · Audi R8 LMS EVO II',cls:'PRO-AM',classPos:9,laps:37,fastest:'1:18.4654',gap:'+1.315',classGap:'+4.893'},
 {overall:10,car:45,drivers:'Brett Hobson / Michael Sheargold',team:'RAM Motorsport / GWR Australia · Mercedes-AMG GT3 EVO',cls:'AM',classPos:1,laps:37,fastest:'1:18.8641',gap:'+0.577',classGap:'LEADER'},
 {overall:11,car:24,drivers:'Hamish Fitzsimmons / Paul Stokell',team:'KFC / Team MPC · Audi R8 LMS EVO II',cls:'TROPHY',classPos:1,laps:37,fastest:'1:18.8441',gap:'+0.437',classGap:'LEADER'},
 {overall:12,car:44,drivers:'Brendon Leitch / Sergio Pires',team:'Geyer Valmont Racing by Tigani · Mercedes-AMG GT3 EVO',cls:'PRO-AM',classPos:10,laps:37,fastest:'1:18.2832',gap:'+0.251',classGap:'+6.157'},
 {overall:13,car:2,drivers:'Valentino Astuti / Darren Currie',team:'Team MPC · Audi R8 LMS EVO II',cls:'PRO-AM',classPos:11,laps:37,fastest:'1:17.9173',gap:'+0.439',classGap:'+6.596'},
 {overall:14,car:47,drivers:'James Koundouris / Theo Koundouris',team:'Supabarn Supermarkets / Tigani · Mercedes-AMG GT3 EVO',cls:'AM',classPos:2,laps:36,fastest:'1:21.1580',gap:'1 lap',classGap:'1 lap'},
 {overall:15,car:9,drivers:'Nick McBride / Marc Cini',team:'Hallmarc / Team MPC · Audi R8 LMS EVO II',cls:'PRO-AM',classPos:12,laps:36,fastest:'1:18.1239',gap:'1 lap',classGap:'1 lap'},
 {overall:16,car:62,drivers:'Jack Wallis / Adam Wallis',team:'Wallis Motorsport · Porsche 911 GT3R',cls:'TROPHY',classPos:2,laps:34,fastest:'1:19.0672',gap:'3 laps',classGap:'3 laps'},
 {overall:'NC',car:7,drivers:'Graeme Dowsett',team:'Team NZ · Mercedes-AMG GT3 EVO',cls:'PRO-AM',classPos:null,laps:8,fastest:'1:22.7769',gap:'NC',classGap:'NC',notClassified:true},
 {overall:'NC',car:71,drivers:'Nathan Halstead',team:'AED Consulting by Tigani · Porsche 911 GT3R',cls:'TROPHY',classPos:null,laps:8,fastest:'1:23.8748',gap:'NC',classGap:'NC',notClassified:true}
];,
  const chartRows=[
 [268,268,268,268,268,268,268,268,268,268,268,268,268,268,268,268,268,268,268,268,268,268,268,268,268,268,268,268,268,268],
 [1,1,1,1,1,1,1,1,1,1,1,1,1,92,92,92,92,268,268,268,268,268,268,268,268,268,268,268,268,268],
 [92,92,92,92,92,92,92,92,92,92,92,92,92,268,268,268,268,268,181,181,181,181,181,181,181,181,181,181,181,181],
 [26,26,26,26,26,26,26,26,26,26,26,26,26,181,181,181,181,181,23,23,23,23,23,23,23,23,23,23,23,23],
 [181,181,181,181,181,181,181,181,181,181,181,181,181,26,26,26,26,26,66,66,66,66,66,66,66,66,66,66,66,66],
 [56,23,23,23,23,23,23,23,23,23,23,23,23,23,23,23,23,23,66,66,66,66,66,66,66,66,66,66,66,66],
 [23,56,66,66,66,66,66,66,66,66,66,66,66,66,66,66,2,66,1,1,1,1,1,1,1,1,1,1,1,1],
 [24,66,66,56,56,24,24,24,24,24,24,24,24,2,2,666,1,56,56,56,56,56,56,56,56,56,56,56,56,56],
 [66,24,24,24,24,44,44,44,44,44,44,44,44,2,666,666,66,56,666,62,62,62,62,62,62,666,666,666,666,666],
 [44,44,44,44,44,2,2,2,2,2,2,2,2,666,56,56,56,62,62,666,666,666,666,666,62,62,62,62,62,62],
 [2,2,2,2,2,56,56,56,56,56,56,56,56,9,9,62,2,45,45,45,45,45,45,45,45,45,45,45,45,45],
 [666,7,7,7,7,666,666,666,666,666,666,666,666,9,44,44,47,47,47,2,24,24,24,24,24,24,24,24,24,24],
 [7,666,47,47,47,7,7,7,47,47,47,47,47,44,24,62,45,45,2,24,47,47,44,44,44,44,44,44,44,44],
 [9,9,666,666,666,47,47,47,45,45,45,45,45,47,47,47,24,24,24,47,44,47,47,47,2,2,2,2,2,2],
 [47,47,45,45,45,45,45,45,9,9,9,9,9,62,62,45,44,44,44,2,2,2,2,2,47,47,47,47,47,47],
 [62,45,9,9,9,9,9,9,62,62,62,62,62,45,45,24,9,9,9,9,9,9,9,9,9,9,9,9,9,9],
 [45,62,62,62,62,62,62,62,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null],
 [71,71,71,71,71,71,71,71,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null,null]
];
const lateLaps={
 31:[92,268,181,23,26,66,1,56,666,62,45,24,44,2,47,9],
 32:[92,268,181,23,26,66,1,56,666,62,45,24,44,2,47,9],
 33:[92,268,181,23,26,66,1,56,666,62,45,24,44,2,47,9],
 34:[92,268,181,23,26,66,1,56,666,62,45,24,44,2,47,9],
 35:[92,268,181,23,26,66,1,56,666,45,24,44,2,47,9],
 36:[92,268,181,23,26,66,1,56,666,45,24,44,2,47,9],
 37:[92,268,181,23,26,66,1,56,666,45,24,44,2]
};
};
