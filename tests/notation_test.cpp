#include "caissa/notation.hpp"
#include <iostream>
#include <stdexcept>
using namespace caissa;
int main(){try {
    auto game=Game::parse("[Event \"Example\"]\n[Result \"*\"]\n1.e4 {center} (1.d4 d5 (1...Nf6)) e5 2.Nf3 Nc6 3.Bb5 a6 *");
    if(game.nodes.size()!=10)throw std::runtime_error("variation node count");
    auto exported=game.pgn();auto copy=Game::parse(exported);
    if(copy.nodes.size()!=game.nodes.size()||copy.pgn()!=exported)throw std::runtime_error("PGN round trip");
    auto p=Position::start();for(auto text:{"e4","e5","Nf3","Nc6","Bc4","Nf6","O-O"}){auto m=parse_san(p,text);if(!m)throw std::runtime_error("SAN move missing");p.make(*m);}
    bool rejected=false;try{Game::parse("1. e4 (1. d4 *");}catch(const InputError&){rejected=true;}if(!rejected)throw std::runtime_error("malformed variation accepted");
    rejected=false;try{Game::parse("1. e5 *");}catch(const InputError&){rejected=true;}if(!rejected)throw std::runtime_error("illegal SAN accepted");
    auto variant=Game::parse("[FEN \"4k3/8/8/8/8/8/8/5KR1 w G - 0 1\"]\n[Variant \"Chess960\"]\n1. O-O *");
    if(variant.nodes.size()!=2||!variant.initial.chess960())throw std::runtime_error("variant tag order");
    auto initial=Position::start();if(parse_san(initial,"e4#"))throw std::runtime_error("incorrect mate marker accepted");
    auto annotated=Game::parse("{Opening note} 1.e4! e5 $2 *");auto annotated_copy=Game::parse(annotated.pgn());
    if(annotated_copy.nodes[0].comment!="Opening note"||annotated_copy.nodes[1].nags!=std::vector<int>{1}||annotated_copy.nodes[2].nags!=std::vector<int>{2})throw std::runtime_error("annotation or leading comment lost");
    const auto plain=Game::parse("[Event \"UTF-8 import\"]\r\n\r\n1.e4 e5 *");
    const auto bom=Game::parse("\xEF\xBB\xBF" "[Event \"UTF-8 import\"]\r\n\r\n1.e4 e5 *");
    if(bom.pgn()!=plain.pgn())throw std::runtime_error("UTF-8 signature changed the game");
    const auto withWindowsComment=Game::parse("1.e4 ; first move\r\ne5 *");
    if(withWindowsComment.nodes[1].comment!=" first move")throw std::runtime_error("CRLF leaked into PGN comment");
    std::cout<<"SAN, nested variations, comments and deterministic PGN export passed\n";
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
