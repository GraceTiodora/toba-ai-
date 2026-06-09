import asyncio
from backend.core.orchestrator import handle_chat


async def main():
    cases = [
        ('Buat rute ke Samosir', {'lat': 2.684, 'lng': 98.875, 'user_id': 'test_user'}),
        ('Saya ingin wisata yang ramah lingkungan dan langsung membantu UMKM lokal', {'lat': 2.684, 'lng': 98.875, 'user_id': 'test_user'}),
        ('Bagaimana jika saya geser kunjungan ke Sabtu pagi instead of Minggu siang?', {'lat': 2.684, 'lng': 98.875, 'user_id': 'test_user'}),
    ]

    for idx, (message, kwargs) in enumerate(cases, 1):
        result = await handle_chat(message, **kwargs)
        print(f'--- {idx} {result["intent"]}')
        print('flow', result['data'].get('agent_flow'))
        trace = result['data'].get('trace') or {}
        print('trace keys', list(trace.keys()))
        print('reply head', result['reply'][:180].replace('\n', ' | '))


if __name__ == '__main__':
    asyncio.run(main())
